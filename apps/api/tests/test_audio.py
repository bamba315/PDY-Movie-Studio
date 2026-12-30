import json
import shutil
import subprocess
import wave

import pytest

from app.core.config import get_settings
from app.services import jobs, speech
from helpers import client, make_project, post, upload
from test_jobs import engine  # noqa: F401  (fixture)

pytestmark = pytest.mark.usefixtures("empty_queue")


def fake_synthesis(calls):
    def write(text, voice, speed, destination):
        calls.append((text, voice, speed))
        with wave.open(str(destination), "wb") as output:
            output.setnchannels(1)
            output.setsampwidth(2)
            output.setframerate(24000)
            output.writeframes(b"\x00\x20" * 24000)

    return write


def cue_of(base):
    return client.get(f"{base}/cues").json()[0]


def test_cue_validation_and_defaults():
    base, _, shot, _ = make_project()
    other, _, other_shot, _ = make_project()
    url = f"{base}/cues"

    assert client.post(url, json={"kind": "dialogue", "text": "Hi"}).status_code == 422
    assert client.post(url, json={"kind": "sfx", "text": "  ", "shot_id": shot}).status_code == 422
    wrong = client.post(url, json={"kind": "sfx", "text": "Door", "shot_id": other_shot})
    assert wrong.status_code == 404
    music = post(url, {"kind": "music", "text": "Warm strings"})
    assert (music["shot_id"], music["volume"], music["status"]) == (None, 0.35, "planned")
    assert client.patch(f"{url}/{music['id']}", json={"text": None}).status_code == 422
    assert client.delete(f"{url}/{music['id']}").status_code == 204
    assert client.get(url).json() == []


def test_dialogue_uses_the_character_voice_and_goes_stale(monkeypatch):
    calls = []
    monkeypatch.setattr(speech, "synthesize", fake_synthesis(calls))
    base, _, shot, _ = make_project()
    ama = post(f"{base}/characters", {"name": "Ama", "voice": "bf_emma"})["id"]
    cue = post(f"{base}/cues", {"kind": "dialogue", "text": "Hello", "shot_id": shot, "character_id": ama})
    post(f"{base}/jobs", {"type": "cue_audio", "target_id": cue["id"]})

    assert jobs.run_next_job() == "succeeded"
    assert calls == [("Hello", "bf_emma", 1.0)]
    assert cue_of(base)["status"] == "ready"
    assert post(f"{base}/jobs/batch", {"type": "cue_audio"})["created"] == []

    client.patch(f"{base}/cues/{cue['id']}", json={"text": "Goodbye"})
    assert cue_of(base)["status"] == "outdated"
    assert len(post(f"{base}/jobs/batch", {"type": "cue_audio"})["created"]) == 1

    assert client.delete(f"{base}/characters/{ama}").status_code == 200
    assert cue_of(base)["character_id"] is None


def test_missing_speech_model_is_explained(monkeypatch, tmp_path):
    monkeypatch.setattr(get_settings(), "kokoro_model_path", tmp_path / "none.onnx")
    base, _, shot, _ = make_project()
    cue = post(f"{base}/cues", {"kind": "dialogue", "text": "Hello", "shot_id": shot})
    post(f"{base}/jobs", {"type": "cue_audio", "target_id": cue["id"]})

    assert jobs.run_next_job() == "failed"
    assert "missing" in client.get(f"{base}/jobs").json()[0]["error"]
    assert client.get("/api/v1/voices").json() == []


@pytest.mark.parametrize(
    "kind,node,field", [("music", "5", "tags"), ("sfx", "3", "text")]
)
def test_music_and_effects_go_to_the_engine(engine, kind, node, field):  # noqa: F811
    engine.output_name = "sound.flac"
    base, _, shot, _ = make_project()
    cue = post(f"{base}/cues", {"kind": kind, "text": "Rain", "shot_id": shot, "seconds": 7})
    post(f"{base}/jobs", {"type": "cue_audio", "target_id": cue["id"]})

    assert jobs.run_next_job() == "succeeded", client.get(f"{base}/jobs").json()[0]["error"]
    workflow = engine.prompts[0]
    assert workflow[node]["inputs"][field] == "Rain"
    assert "{{" not in json.dumps(workflow)
    assert client.get(f"{base}/media").json()[0]["owner_type"] == "cue"


def test_deleting_a_shot_removes_its_cues_and_audio():
    base, scene, shot, _ = make_project()
    cue = post(f"{base}/cues", {"kind": "sfx", "text": "Door", "shot_id": shot})
    assert upload(base, "cue", cue["id"], "door.wav", b"x").status_code == 201

    assert client.delete(f"{base}/scenes/{scene}/shots/{shot}").status_code == 200
    assert client.get(f"{base}/cues").json() == []
    assert client.get(f"{base}/media").json() == []


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="FFmpeg is not installed")
def test_cues_are_placed_on_the_film_timeline(tmp_path):
    base, _, shot, _ = make_project()  # one two-second shot
    clip = tmp_path / "clip.mp4"
    tone = tmp_path / "tone.wav"
    for target, source in ((clip, "color=s=64x64:d=2"), (tone, "sine=frequency=440:duration=0.4")):
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", source, str(target)], check=True)
    assert upload(base, "shot", shot, "clip.mp4", clip.read_bytes()).status_code == 201
    cue = post(f"{base}/cues", {"kind": "sfx", "text": "Beep", "shot_id": shot, "start_offset": 1.0})
    assert upload(base, "cue", cue["id"], "tone.wav", tone.read_bytes()).status_code == 201

    post(f"{base}/jobs", {"type": "assemble_film", "target_id": base.rsplit("/", 1)[1]})
    assert jobs.run_next_job() == "succeeded", client.get(f"{base}/jobs").json()[0]["error"]
    film = client.get(f"{base}/media", params={"owner_type": "project"}).json()[0]
    report = subprocess.run(
        ["ffmpeg", "-i", str(get_settings().media_root / film["path"]),
         "-af", "silencedetect=noise=-50dB:d=0.2", "-f", "null", "-"],
        capture_output=True, text=True, check=True,
    ).stderr
    first_sound = float(report.split("silence_end: ")[1].split()[0])
    assert abs(first_sound - 1.0) < 0.1
