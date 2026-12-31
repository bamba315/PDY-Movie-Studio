"""Turn one prompt into a whole production using a local language model.

The film is written in layers (bible, scene outline, then shots per scene) so
that long films fit the model's context. Progress is checkpointed to disk, and
the database is filled in a single transaction at the end.
"""

import json
import math
from typing import Literal
from uuid import uuid4

import httpx
from pydantic import BaseModel, Field, ValidationError

from app.core.config import get_settings
from app.services import media_store
from app.services.common import utc_now
from app.services.job_errors import JobError, RetryableJobError
from app.services.project_database import get_connection

SHOT_SECONDS = 4.5
SHOTS_PER_SCENE = 10
SCENES_PER_CALL = 15
VOICES = {
    "female": ["af_heart", "af_bella", "af_nicole", "bf_emma", "af_sarah", "bf_isabella"],
    "male": ["am_michael", "am_fenrir", "bm_george", "am_puck", "bm_fable", "am_onyx"],
}
SYSTEM = (
    "You are the writer and director of an animated feature. Write vivid, specific, "
    "family-appropriate material unless the brief says otherwise. Visual prompts describe "
    "only what a camera sees. Always refer to characters by their exact names."
)


class Person(BaseModel):
    name: str
    role: Literal["protagonist", "antagonist", "supporting", "background"]
    voice_gender: Literal["female", "male"]
    description: str
    visual_prompt: str = Field(description="face, skin marks, hair, body, clothing")


class Place(BaseModel):
    name: str
    description: str
    visual_prompt: str


class Bible(BaseModel):
    title: str
    genre: str
    logline: str
    visual_style: str
    characters: list[Person] = Field(min_length=1, max_length=12)
    locations: list[Place] = Field(min_length=1, max_length=20)


class SceneIdea(BaseModel):
    title: str
    location: str
    summary: str


class Outline(BaseModel):
    scenes: list[SceneIdea] = Field(min_length=1)


class Line(BaseModel):
    speaker: str
    text: str


class ShotIdea(BaseModel):
    title: str
    action: str
    camera: str
    visual_prompt: str
    seconds: int = Field(ge=2, le=5)
    dialogue: Line | None = None
    sound_effect: str | None = None


class Scene(BaseModel):
    music: str = Field(description="style and instruments of the underscore")
    ambience: str = Field(default="", description="continuous background sound of the place")
    shots: list[ShotIdea] = Field(min_length=1, max_length=16)


class Writer:
    def __init__(self):
        settings = get_settings()
        self.model = settings.ollama_model
        self.http = httpx.Client(
            base_url=settings.ollama_base_url.rstrip("/"), timeout=settings.ollama_timeout_seconds
        )

    def _post(self, path: str, body: dict) -> dict:
        try:
            response = self.http.post(path, json=body)
        except httpx.HTTPError as exc:
            raise RetryableJobError(f"Cannot reach Ollama. Is it running? ({type(exc).__name__})") from exc
        if response.status_code == 404:
            raise JobError(f"Story model missing. Run: ollama pull {self.model}")
        if response.status_code != 200:
            raise RetryableJobError(f"Ollama failed: {response.text[:300]}")
        return response.json()

    def ask(self, shape: type[BaseModel], request: str):
        schema = shape.model_json_schema()
        problem = None
        for _ in range(3):
            reply = self._post("/api/chat", {
                "model": self.model,
                "stream": False,
                "think": False,
                "format": schema,
                "keep_alive": "5m",
                "options": {"num_ctx": 16384},
                "messages": [
                    {"role": "system", "content": SYSTEM},
                    {"role": "user", "content": f"{request}\n\nReply as JSON matching: {json.dumps(schema)}"},
                ],
            })
            try:
                return shape.model_validate_json(reply["message"]["content"])
            except (ValidationError, KeyError) as exc:
                problem = exc
        raise JobError(f"The story model kept returning unusable text: {str(problem)[:300]}")

    def unload(self) -> None:
        """Free the graphics memory for image and video work."""
        try:
            self.http.post("/api/generate", json={"model": self.model, "keep_alive": 0})
        except httpx.HTTPError:
            pass
        self.http.close()


def free_comfyui_memory() -> None:
    try:
        httpx.post(
            f"{get_settings().comfyui_base_url.rstrip('/')}/free",
            json={"unload_models": True, "free_memory": True}, timeout=10,
        )
    except httpx.HTTPError:
        pass  # ComfyUI does not need to be running to write a story.


def plan(minutes: int) -> tuple[int, int]:
    shots = max(1, round(minutes * 60 / SHOT_SECONDS))
    scenes = math.ceil(shots / SHOTS_PER_SCENE)
    return scenes, math.ceil(shots / scenes)


def draft_story(writer, prompt: str, minutes: int, checkpoint, context) -> dict:
    scene_count, shot_count = plan(minutes)
    try:
        draft = json.loads(checkpoint.read_text(encoding="utf-8"))
        if draft["brief"] != [prompt, minutes]:
            draft = None
    except (OSError, ValueError, KeyError):
        draft = None
    draft = draft or {"brief": [prompt, minutes], "bible": None, "outline": [], "scenes": []}

    def keep():
        checkpoint.parent.mkdir(parents=True, exist_ok=True)
        checkpoint.write_text(json.dumps(draft), encoding="utf-8")

    brief = f"Brief for a film of about {minutes} minutes:\n{prompt}"
    if draft["bible"] is None:
        draft["bible"] = writer.ask(Bible, f"{brief}\n\nCreate the title, cast and locations.").model_dump()
        keep()
    bible = json.dumps(draft["bible"])

    while len(draft["outline"]) < scene_count:
        context.check_cancelled()
        done = len(draft["outline"])
        wanted = min(SCENES_PER_CALL, scene_count - done)
        earlier = "\n".join(f"{n}. {s['title']}: {s['summary']}" for n, s in enumerate(draft["outline"], 1))
        outline = writer.ask(Outline, (
            f"{brief}\nStory bible: {bible}\nScenes so far:\n{earlier or 'none'}\n\n"
            f"Outline scenes {done + 1} to {done + wanted} of {scene_count}. "
            "The story must reach its ending exactly at the last scene."
        ))
        draft["outline"] += [s.model_dump() for s in outline.scenes[:wanted]]
        keep()

    while len(draft["scenes"]) < scene_count:
        context.check_cancelled()
        index = len(draft["scenes"])
        previous = draft["outline"][index - 1]["summary"] if index else "This is the opening."
        scene = writer.ask(Scene, (
            f"{brief}\nStory bible: {bible}\nPreviously: {previous}\n"
            f"This scene: {json.dumps(draft['outline'][index])}\n\n"
            f"Break it into {shot_count} shots of 2 to 5 seconds. A shot has at most one short "
            "line of dialogue, spoken by a character in the bible or by Narrator."
        ))
        draft["scenes"].append(scene.model_dump())
        keep()
        context.progress(0.1 + 0.85 * (index + 1) / scene_count)
    return draft


def insert(connection, table: str, **record) -> str:
    record = {"id": str(uuid4()), **record}
    connection.execute(
        f"INSERT INTO {table} ({', '.join(record)}) VALUES ({', '.join('?' * len(record))})",
        list(record.values()),
    )
    return record["id"]


def save(project_id: str, draft: dict) -> None:
    bible, now = draft["bible"], utc_now()
    stamps = {"created_at": now, "updated_at": now}
    with get_connection() as connection:
        connection.execute("BEGIN IMMEDIATE")
        project = connection.execute("SELECT * FROM projects WHERE id = ?", (project_id,)).fetchone()
        if project is None:
            raise JobError("The production was deleted")
        if connection.execute("SELECT 1 FROM scenes WHERE project_id = ?", (project_id,)).fetchone():
            raise JobError("This production already has scenes")

        people, voices_used = {}, {"female": 0, "male": 0}
        existing = {
            row["name"].lower(): row["id"]
            for row in connection.execute("SELECT id, name FROM characters WHERE project_id = ?", (project_id,))
        }
        for person in bible["characters"]:
            name = person["name"].strip()[:150]
            if not name or name.lower() in people:
                continue
            if name.lower() in existing:
                people[name.lower()] = existing[name.lower()]
                continue
            gender = person["voice_gender"]
            voice = VOICES[gender][voices_used[gender] % len(VOICES[gender])]
            voices_used[gender] += 1
            people[name.lower()] = insert(
                connection, "characters", project_id=project_id, name=name, role=person["role"],
                description=person["description"][:5000], visual_prompt=person["visual_prompt"][:10000],
                voice_description="", voice=voice, **stamps,
            )

        for place in bible["locations"]:
            connection.execute(
                "INSERT OR IGNORE INTO assets (id, project_id, kind, name, description, "
                "visual_prompt, created_at, updated_at) VALUES (?, ?, 'location', ?, ?, ?, ?, ?)",
                (str(uuid4()), project_id, place["name"].strip()[:150],
                 place["description"][:5000], place["visual_prompt"][:10000], now, now),
            )

        script = [bible["title"].upper(), "", bible["logline"]]
        # A look chosen for the production wins over the writer's suggestion.
        style = "" if project["visual_style"] else bible["visual_style"][:500]
        for number, (idea, scene) in enumerate(zip(draft["outline"], draft["scenes"]), 1):
            scene_id = insert(
                connection, "scenes", project_id=project_id, scene_number=number,
                title=idea["title"][:200] or f"Scene {number}", location=idea["location"][:200],
                summary=idea["summary"][:5000],
                duration_seconds=sum(s["seconds"] for s in scene["shots"]), **stamps,
            )
            script += ["", f"SCENE {number}: {idea['title']} ({idea['location']})", idea["summary"]]
            first_shot = None
            for shot_number, shot in enumerate(scene["shots"], 1):
                title = shot["title"][:160] or f"Shot {shot_number}"
                visual = ", ".join(filter(None, (shot["visual_prompt"], style)))[:10000]
                shot_id = insert(
                    connection, "shots", scene_id=scene_id, shot_number=shot_number, title=title,
                    description=shot["action"][:5000], camera_angle=shot["camera"][:300],
                    visual_prompt=visual, duration_seconds=shot["seconds"], status="planned", **stamps,
                )
                first_shot = first_shot or shot_id
                insert(
                    connection, "storyboard_panels", project_id=project_id, shot_id=shot_id,
                    panel_number=1, title=title, description=shot["action"][:5000],
                    visual_prompt=visual, camera_framing=shot["camera"][:300],
                    image_path=None, status="planned", **stamps,
                )
                cue = {"project_id": project_id, "shot_id": shot_id, **stamps}
                line = shot.get("dialogue")
                if line and line["text"].strip():
                    insert(
                        connection, "audio_cues", kind="dialogue", text=line["text"].strip()[:2000],
                        character_id=people.get(line["speaker"].strip().lower()), volume=1.0, **cue,
                    )
                    script.append(f"{line['speaker']}: {line['text']}")
                if (shot.get("sound_effect") or "").strip():
                    insert(
                        connection, "audio_cues", kind="sfx", text=shot["sound_effect"].strip()[:2000],
                        seconds=shot["seconds"], volume=0.8, **cue,
                    )
            if scene.get("ambience", "").strip() and first_shot:
                length = sum(s["seconds"] for s in scene["shots"])
                insert(
                    connection, "audio_cues", project_id=project_id, shot_id=first_shot, kind="sfx",
                    text=f"Ambience: {scene['ambience'].strip()}"[:2000],
                    seconds=min(max(length, 1), 60), volume=0.3, **stamps,
                )
            if scene["music"].strip():
                length = sum(s["seconds"] for s in scene["shots"])
                insert(
                    connection, "audio_cues", project_id=project_id, shot_id=first_shot, kind="music",
                    text=scene["music"].strip()[:2000], seconds=min(max(length, 1), 600),
                    volume=0.35, **stamps,
                )

        connection.execute(
            "INSERT INTO screenplays (id, project_id, content, updated_at) VALUES (?, ?, ?, ?) "
            "ON CONFLICT(project_id) DO UPDATE SET content = excluded.content, "
            "updated_at = excluded.updated_at WHERE trim(screenplays.content) = ''",
            (str(uuid4()), project_id, "\n".join(script)[:1000000], now),
        )
        connection.execute(
            "UPDATE projects SET genre = CASE WHEN genre = '' THEN ? ELSE genre END, "
            "description = CASE WHEN description = '' THEN ? ELSE description END, "
            "updated_at = ? WHERE id = ?",
            (bible["genre"][:80], bible["logline"][:5000], now, project_id),
        )
        # A title that is only the start of the prompt was a placeholder.
        if draft["brief"][0].startswith(project["title"].removesuffix("...")) and bible["title"].strip():
            connection.execute(
                "UPDATE projects SET title = ? WHERE id = ?",
                (bible["title"].strip()[:150], project_id),
            )


def write_story(job: dict, context) -> None:
    params, project_id = job["params"], job["project_id"]
    checkpoint = media_store.absolute_path(f"{project_id}/story_draft.json")
    free_comfyui_memory()
    writer = Writer()
    try:
        context.progress(0.05)
        draft = draft_story(writer, params["prompt"], params.get("minutes") or 3, checkpoint, context)
    finally:
        writer.unload()
    context.check_cancelled()
    save(project_id, draft)
    checkpoint.unlink(missing_ok=True)
