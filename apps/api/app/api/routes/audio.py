from uuid import uuid4

from fastapi import APIRouter, HTTPException, status

from app.models.audio import CueCreate, CueUpdate
from app.services import media_store, speech
from app.services.common import require_project, update_fields, utc_now
from app.services.deletion import prune_orphans
from app.services.project_database import get_connection

router = APIRouter(tags=["Audio"])

DEFAULT_VOLUME = {"dialogue": 1.0, "sfx": 0.8, "music": 0.35}
# Changing one of these means existing audio no longer matches the cue.
SOUND_FIELDS = {"text", "lyrics", "voice", "speed", "seconds", "bpm", "character_id"}


def require_cue(connection, project_id: str, cue_id: str):
    row = connection.execute(
        "SELECT * FROM audio_cues WHERE id = ? AND project_id = ?", (cue_id, project_id)
    ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Audio cue not found")
    return row


def check_links(connection, project_id: str, kind: str, shot_id, character_id) -> None:
    if kind != "music" and not shot_id:
        raise HTTPException(status_code=422, detail=f"A {kind} cue needs a shot")
    if kind != "dialogue" and character_id:
        raise HTTPException(status_code=422, detail="Only dialogue has a character")
    for owner_type, owner_id in (("shot", shot_id), ("character", character_id)):
        if owner_id and not media_store.owner_belongs_to_project(
            connection, project_id, owner_type, owner_id
        ):
            raise HTTPException(status_code=404, detail=f"{owner_type.title()} not found")


@router.get("/voices")
def list_voices():
    """Empty when speech is not set up on this machine."""
    return speech.available_voices()


@router.get("/projects/{project_id}/cues")
def list_cues(project_id: str):
    with get_connection() as connection:
        require_project(connection, project_id)
        rows = connection.execute(
            "SELECT * FROM audio_cues WHERE project_id = ? ORDER BY start_offset, created_at",
            (project_id,),
        ).fetchall()
    return [dict(row) for row in rows]


@router.post("/projects/{project_id}/cues", status_code=status.HTTP_201_CREATED)
def create_cue(project_id: str, payload: CueCreate):
    record = payload.model_dump()
    if record["volume"] is None:
        record["volume"] = DEFAULT_VOLUME[payload.kind]
    now = utc_now()
    record |= {"id": str(uuid4()), "project_id": project_id, "created_at": now, "updated_at": now}
    with get_connection() as connection:
        require_project(connection, project_id)
        check_links(connection, project_id, payload.kind, payload.shot_id, payload.character_id)
        connection.execute(
            f"INSERT INTO audio_cues ({', '.join(record)}) "
            f"VALUES ({', '.join('?' * len(record))})",
            list(record.values()),
        )
        return dict(require_cue(connection, project_id, record["id"]))


@router.patch("/projects/{project_id}/cues/{cue_id}")
def update_cue(project_id: str, cue_id: str, payload: CueUpdate):
    changes = update_fields(payload, nullable=("shot_id", "character_id", "seconds", "bpm"))
    with get_connection() as connection:
        old = require_cue(connection, project_id, cue_id)
        merged = dict(old) | changes
        check_links(connection, project_id, old["kind"], merged["shot_id"], merged["character_id"])
        stale = any(changes[f] != old[f] for f in SOUND_FIELDS & changes.keys())
        if stale and media_store.latest(connection, "cue", cue_id, "audio"):
            changes["status"] = "outdated"
        changes["updated_at"] = utc_now()
        assignments = ", ".join(f"{field} = ?" for field in changes)
        connection.execute(
            f"UPDATE audio_cues SET {assignments} WHERE id = ?", (*changes.values(), cue_id)
        )
        return dict(require_cue(connection, project_id, cue_id))


@router.delete("/projects/{project_id}/cues/{cue_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_cue(project_id: str, cue_id: str):
    with get_connection() as connection:
        require_cue(connection, project_id, cue_id)
        connection.execute("DELETE FROM audio_cues WHERE id = ?", (cue_id,))
        paths = prune_orphans(connection)
    media_store.remove_files(paths)


@router.post("/projects/{project_id}/ambience", status_code=status.HTTP_201_CREATED)
def add_ambience(project_id: str):
    """Give every scene that has none a background-sound cue on its first shot."""
    now = utc_now()
    created = []
    with get_connection() as connection:
        require_project(connection, project_id)
        for scene in connection.execute(
            "SELECT * FROM scenes WHERE project_id = ? ORDER BY scene_number", (project_id,)
        ).fetchall():
            shots = connection.execute(
                "SELECT id, duration_seconds FROM shots WHERE scene_id = ? ORDER BY shot_number",
                (scene["id"],),
            ).fetchall()
            if not shots or connection.execute(
                "SELECT 1 FROM audio_cues WHERE shot_id = ? AND text LIKE 'Ambience:%'",
                (shots[0]["id"],),
            ).fetchone():
                continue
            place = ", ".join(filter(None, (scene["location"], scene["summary"]))) or scene["title"]
            length = sum(shot["duration_seconds"] or 5 for shot in shots)
            cue_id = str(uuid4())
            connection.execute(
                "INSERT INTO audio_cues (id, project_id, shot_id, kind, text, seconds, volume, "
                "created_at, updated_at) VALUES (?, ?, ?, 'sfx', ?, ?, 0.3, ?, ?)",
                (cue_id, project_id, shots[0]["id"],
                 f"Ambience: background sound of {place}"[:2000], min(length, 60), now, now),
            )
            created.append(cue_id)
    return {"created": created}
