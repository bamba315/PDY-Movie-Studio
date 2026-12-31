import shutil
import subprocess

import pytest

from app.core.config import get_settings
from app.services import jobs
from app.services.ltx import add_frames
from tests.helpers import client, make_project, post, upload
from tests.test_jobs import engine  # noqa: F401  (stub ComfyUI)


def test_ltx_shots_speak_and_keep_the_chosen_look(engine):  # noqa: F811
    engine.output_name = "ltxtalk_1.mp4"
    base, scene, shot, panel = make_project()
    assert client.patch(base, json={"video_engine": "ltx", "visual_style": "3d"}).status_code == 200
    post(f"{base}/cues", {"kind": "dialogue", "shot_id": shot, "text": "The rains are coming."})
    upload(base, "panel", panel, "start.png", b"png")
    post(f"{base}/jobs", {"type": "shot_video", "target_id": shot})
    assert jobs.run_next_job() == "succeeded", client.get(f"{base}/jobs").json()[0]["error"]

    sent = engine.prompts[0]
    assert 'says: "The rains are coming."' in sent["6"]["inputs"]["text"]
    assert "3D animated" in sent["6"]["inputs"]["text"]
    assert sent["28"]["inputs"]["filename_prefix"] == "pdy/ltxtalk"
    assert sent["11"]["inputs"]["video_latent"] == ["60", 0]
    assert "70" not in sent  # one picture, so nothing pins the last frame


def test_two_pictures_pin_the_first_and_last_frame():
    workflow = {n: {"inputs": {"video_latent": [n, 0]}} for n in ("11", "19")}
    workflow.update({n: {"inputs": {}} for n in ("15", "18", "22", "25")})
    add_frames(workflow, "a.png", "b.png", 1280, 704)
    assert workflow["70"]["inputs"]["latent"] == ["60", 0]
    assert workflow["11"]["inputs"]["video_latent"] == ["70", 2]
    assert workflow["18"]["inputs"]["samples"] == ["71", 2]
    assert workflow["25"]["inputs"]["samples"] == ["81", 2]


def test_ambience_is_added_once_per_scene():
    base, *_ = make_project()
    url = f"{base}/ambience"
    assert len(client.post(url).json()["created"]) == 1
    assert client.post(url).json()["created"] == []
    assert client.get(f"{base}/cues").json()[0]["text"].startswith("Ambience:")


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="FFmpeg is not installed")
def test_film_keeps_the_sound_inside_a_clip(tmp_path):
    clip = tmp_path / "ltxtalk.mp4"
    subprocess.run(
        ["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=c=blue:s=320x180:d=2", "-f", "lavfi",
         "-i", "sine=frequency=440:duration=2", "-shortest", str(clip)], check=True,
    )
    base, scene, shot, panel = make_project()
    upload(base, "shot", shot, "ltxtalk_1.mp4", clip.read_bytes())
    post(f"{base}/jobs", {"type": "assemble_film", "target_id": base.rsplit("/", 1)[1]})
    assert jobs.run_next_job() == "succeeded", client.get(f"{base}/jobs").json()[0]["error"]
    film = client.get(f"{base}/media", params={"owner_type": "project"}).json()[0]
    report = subprocess.run(
        ["ffmpeg", "-i", str(get_settings().media_root / film["path"]), "-af", "volumedetect",
         "-f", "null", "-"], capture_output=True, text=True,
    ).stderr
    assert float(report.split("max_volume:")[1].split()[0]) > -40  # not silence
