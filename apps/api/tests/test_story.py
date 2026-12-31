import json

import pytest

from app.services import jobs, story
from tests.helpers import PROJECTS, client, make_project, post, upload
from tests.test_jobs import engine  # noqa: F401  (stub ComfyUI)


def reply(shape):
    if shape is story.Bible:
        return shape(
            title="The Drum", genre="Adventure", logline="A girl calls the rain.",
            visual_style="hand painted",
            characters=[{"name": "Ama", "role": "protagonist", "voice_gender": "female",
                         "description": "A girl", "visual_prompt": "mole on left cheek"}],
            locations=[{"name": "Village", "description": "Huts", "visual_prompt": "huts at dawn"}],
        )
    if shape is story.Outline:
        return shape(scenes=[{"title": "Dawn", "location": "Village", "summary": "Ama wakes."}] * 15)
    return shape(music="soft kora", shots=[{
        "title": "Wake", "action": "Ama opens her eyes", "camera": "close up",
        "visual_prompt": "Ama waking", "seconds": 4,
        "dialogue": {"speaker": "Ama", "text": "Today."}, "sound_effect": "birds",
    }])


class StubWriter:
    calls = 0
    fail_after = None

    def ask(self, shape, request):
        StubWriter.calls += 1
        if StubWriter.fail_after and StubWriter.calls > StubWriter.fail_after:
            raise story.JobError("model stopped")
        return reply(shape)

    def unload(self):
        pass


@pytest.fixture
def writer(monkeypatch):
    StubWriter.calls, StubWriter.fail_after = 0, None
    monkeypatch.setattr(story, "Writer", StubWriter)
    monkeypatch.setattr(story, "free_comfyui_memory", lambda: None)
    return StubWriter


def start(base, project, **params):
    return client.post(f"{base}/jobs", json={"type": "story", "target_id": project, "params": params})


def new_project():
    project = post(PROJECTS, {"title": "Idea"})["id"]
    return project, f"{PROJECTS}/{project}"


def test_one_prompt_builds_a_production(writer):
    project, base = new_project()
    assert start(base, project, prompt="A girl calls the rain with a drum", minutes=2).status_code == 201
    assert jobs.run_next_job() == "succeeded", client.get(f"{base}/jobs").json()[0]["error"]

    ama = client.get(f"{base}/characters").json()[0]
    assert (ama["name"], ama["voice"]) == ("Ama", "af_heart")
    assert len(client.get(f"{base}/scenes").json()) == story.plan(2)[0] == 3
    assert len(client.get(f"{base}/shots").json()) == 3
    assert len(client.get(f"{base}/storyboards").json()) == 3
    cues = client.get(f"{base}/cues").json()
    assert sorted(c["kind"] for c in cues) == ["dialogue"] * 3 + ["music"] * 3 + ["sfx"] * 3
    assert next(c for c in cues if c["kind"] == "dialogue")["character_id"] == ama["id"]
    assert "Ama: Today." in client.get(f"{base}/screenplay").json()["content"]
    assert client.get(base).json()["title"] == "Idea"  # a chosen title is kept


def test_a_placeholder_title_is_replaced(writer):
    prompt = "A girl calls the rain with a drum"
    project = post(PROJECTS, {"title": prompt})["id"]
    base = f"{PROJECTS}/{project}"
    start(base, project, prompt=prompt, minutes=1)
    assert jobs.run_next_job() == "succeeded"
    assert client.get(base).json()["title"] == "The Drum"


def test_a_retry_resumes_from_the_checkpoint(writer):
    project, base = new_project()
    writer.fail_after = 3
    start(base, project, prompt="A girl calls the rain with a drum", minutes=2)
    assert jobs.run_next_job() == "failed"
    assert client.get(f"{base}/scenes").json() == []

    writer.calls, writer.fail_after = 0, None
    start(base, project, prompt="A girl calls the rain with a drum", minutes=2)
    assert jobs.run_next_job() == "succeeded"
    assert writer.calls == 2  # only the two scenes that were missing


def test_story_needs_a_prompt_and_an_empty_production(writer):
    project, base = new_project()
    assert start(base, project).status_code == 422
    base, *_ = make_project()
    assert start(base, base.rsplit("/", 1)[1], prompt="Another film entirely").status_code == 409


def test_storyboard_uses_the_character_reference(engine):  # noqa: F811
    base, _, shot, panel = make_project()
    ama = post(f"{base}/characters", {"name": "Ama", "visual_prompt": "mole on left cheek"})
    assert upload(base, "character", ama["id"], "ama.png", b"png").status_code == 201
    scene = client.get(f"{base}/scenes").json()[0]["id"]
    client.patch(f"{base}/scenes/{scene}/shots/{shot}", json={"description": "Ama runs"})
    post(f"{base}/jobs", {"type": "storyboard_image", "target_id": panel})
    assert jobs.run_next_job() == "succeeded", client.get(f"{base}/jobs").json()[0]["error"]

    sent = engine.prompts[0]
    assert "mole on left cheek" in sent["4"]["inputs"]["text"]
    assert sent["10"]["inputs"]["positive"] == ["103", 0]
    assert sent["100"]["class_type"] == "LoadImage"


def test_sharpening_needs_a_video_and_runs_once(engine):  # noqa: F811
    engine.output_name = "sharp_1.mp4"
    base, _, shot, _ = make_project()
    body = {"type": "video_upscale", "target_id": shot}
    assert client.post(f"{base}/jobs", json=body).status_code == 422
    upload(base, "shot", shot, "video.mp4", b"clip")
    post(f"{base}/jobs", body)
    assert jobs.run_next_job() == "succeeded", client.get(f"{base}/jobs").json()[0]["error"]
    assert engine.prompts[0]["1"]["inputs"]["file"]
    batch = post(f"{base}/jobs/batch", {"type": "video_upscale"})
    assert batch["created"] == []
