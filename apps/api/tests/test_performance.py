"""The character tools are replaced by small scripts that check how they were called."""

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
from helpers import client, make_project, post, upload

from app.core.config import get_settings
from app.services import aitools, jobs

COPY_FACE = """import shutil, sys
args = dict(zip(sys.argv[2::2], sys.argv[3::2]))
assert args["--processors"] == "face_swapper"
shutil.copy(args["--target-path"], args["--output-path"])
"""


@pytest.fixture
def tools(tmp_path, monkeypatch):
    monkeypatch.setattr(get_settings(), "ai_tools_dir", tmp_path)
    return tmp_path


def install(root: Path, tool: str, script: str, body: str):
    python = root / tool / "venv" / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    python.parent.mkdir(parents=True)
    os.symlink(sys.executable, python)
    (root / tool / "source").mkdir()
    (root / tool / "source" / script).write_text(body)
    (root / tool / ".ready").touch()


def take(tmp_path) -> bytes:
    path = tmp_path / "take.mp4"
    subprocess.run([get_settings().ffmpeg_path, "-v", "error", "-f", "lavfi", "-i",
                    "testsrc=duration=1:size=320x240", str(path)], check=True)
    return path.read_bytes()


def run(base, job_type, target):
    job = post(f"{base}/jobs", {"type": job_type, "target_id": target})
    while jobs.run_next_job() is None:
        pass
    return client.get(f"{base}/jobs/{job['id']}").json()


def test_a_missing_tool_says_how_to_install_it(tools):
    base, _, shot, _ = make_project()
    job = run(base, "face_swap", shot)
    assert job["status"] == "failed"
    assert "Set up AI tools" in job["error"]


@pytest.mark.skipif(os.name == "nt" or not shutil.which("ffmpeg"), reason="needs symlinks and FFmpeg")
def test_face_swap_makes_a_new_take_from_the_cast_picture(tools, tmp_path):
    install(tools, "faceswap", "facefusion.py", COPY_FACE)
    base, _, shot, _ = make_project()
    upload(base, "shot", shot, "take.mp4", take(tmp_path))
    assert "reference picture" in run(base, "face_swap", shot)["error"]

    hero = post(f"{base}/characters", {"name": "Shot"})["id"]
    upload(base, "character", hero, "face.png", b"picture")
    job = run(base, "face_swap", shot)

    assert job["status"] == "succeeded", job["error"]
    videos = client.get(f"{base}/media", params={"owner_type": "shot", "owner_id": shot}).json()
    assert videos[0]["name"] == "faceswap.mp4"


def test_cloned_voice_needs_a_sample(tools):
    (tools / "voice").mkdir()
    (tools / "voice" / ".ready").touch()
    base, _, shot, _ = make_project()
    hero = post(f"{base}/characters", {"name": "Ama"})["id"]
    cue = post(f"{base}/cues", {"kind": "dialogue", "text": "Hello", "shot_id": shot,
                                "character_id": hero})["id"]
    assert "voice sample" in run(base, "clone_voice", cue)["error"]
    assert aitools.installed()["voice"]


def test_music_search_offers_only_licences_a_film_can_use(monkeypatch):
    from app.api.routes import music

    docs = [
        {"identifier": "ok", "licenseurl": "https://creativecommons.org/licenses/by/4.0/"},
        {"identifier": "noncommercial", "licenseurl": "https://creativecommons.org/licenses/by-nc/4.0/"},
        {"identifier": "noderivs", "licenseurl": "https://creativecommons.org/licenses/by-nd/4.0/"},
    ]
    monkeypatch.setattr(music, "fetch_json", lambda *a, **k: {"response": {"docs": docs}})
    base, _, _, _ = make_project()

    assert [t["identifier"] for t in client.get(f"{base}/music", params={"q": "calm"}).json()] == ["ok"]
    assert client.get(f"{base}/music", params={"q": "a"}).status_code == 422
    assert client.post(f"{base}/music", json={"identifier": "../etc"}).status_code == 422
