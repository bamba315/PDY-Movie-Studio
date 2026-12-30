"""Job queue behaviour, run against a small local server that speaks ComfyUI's API."""

import json
import shutil
import subprocess
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

from app.core.config import get_settings
from app.services import assembly, jobs
from helpers import client, make_project, post, upload

pytestmark = pytest.mark.usefixtures("empty_queue")


class StubEngine(BaseHTTPRequestHandler):
    prompts: list = []
    fail = False
    output_name = "out.png"

    def reply(self, body, code=200):
        data = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_POST(self):
        body = self.rfile.read(int(self.headers["Content-Length"]))
        if self.path == "/upload/image":
            return self.reply({"name": "start.png", "subfolder": ""})
        if self.path == "/prompt":
            StubEngine.prompts.append(json.loads(body)["prompt"])
            return self.reply({"prompt_id": f"p{len(StubEngine.prompts)}"})
        return self.reply({})

    def do_GET(self):
        if self.path.startswith("/history/"):
            prompt = self.path.rsplit("/", 1)[1]
            output = {"filename": StubEngine.output_name, "subfolder": "", "type": "output"}
            status = {"status_str": "error" if StubEngine.fail else "success", "messages": []}
            return self.reply({prompt: {"status": status, "outputs": {"7": {"images": [output]}}}})
        if self.path == "/queue":
            return self.reply({"queue_running": [], "queue_pending": []})
        return self.reply(b"generated-bytes")

    def log_message(self, *args):
        pass


@pytest.fixture
def engine(monkeypatch):
    StubEngine.prompts, StubEngine.fail, StubEngine.output_name = [], False, "out.png"
    server = ThreadingHTTPServer(("127.0.0.1", 0), StubEngine)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    monkeypatch.setattr(
        get_settings(), "comfyui_base_url", f"http://127.0.0.1:{server.server_port}"
    )
    yield StubEngine
    server.shutdown()
    server.server_close()


def job_of(base, job):
    return client.get(f"{base}/jobs/{job['id']}").json()


def panel_of(base):
    return client.get(f"{base}/storyboards").json()[0]


def test_storyboard_image_job_stores_output(engine):
    base, _, _, panel = make_project()
    job = post(f"{base}/jobs", {"type": "storyboard_image", "target_id": panel})
    assert panel_of(base)["status"] == "generating"

    assert jobs.run_next_job() == "succeeded"

    done = job_of(base, job)
    assert (done["status"], done["progress"]) == ("succeeded", 1)
    assert done["params"]["seed"] == engine.prompts[0]["8"]["inputs"]["seed"]
    media = client.get(f"{base}/media").json()[0]
    assert client.get(f"{base}/media/{media['id']}/file").content == b"generated-bytes"
    assert panel_of(base)["status"] == "ready"
    assert panel_of(base)["image_path"] == media["path"]


def test_shot_video_starts_from_the_storyboard_image(engine):
    engine.output_name = "clip.mp4"
    base, _, shot, panel = make_project()
    assert upload(base, "panel", panel, "frame.png", b"png").status_code == 201
    post(f"{base}/jobs", {"type": "shot_video", "target_id": shot})

    assert jobs.run_next_job() == "succeeded"

    workflow = engine.prompts[0]
    assert workflow["12"]["inputs"]["image"] == "start.png"
    assert workflow["7"]["inputs"]["length"] == 49


def test_engine_failure_is_recorded_and_can_be_retried(engine):
    engine.fail = True
    base, _, _, panel = make_project()
    job = post(f"{base}/jobs", {"type": "storyboard_image", "target_id": panel})

    assert jobs.run_next_job() == "failed"
    assert "execution failed" in job_of(base, job)["error"]
    assert panel_of(base)["status"] == "failed"

    retried = post(f"{base}/jobs/{job['id']}/retry", {})
    assert retried["params"]["seed"] == job_of(base, job)["params"]["seed"]


def test_unreachable_engine_is_retried_then_fails(monkeypatch):
    monkeypatch.setattr(get_settings(), "comfyui_base_url", "http://127.0.0.1:1")
    base, _, _, panel = make_project()
    job = post(f"{base}/jobs", {"type": "storyboard_image", "target_id": panel})

    assert [jobs.run_next_job() for _ in range(3)] == ["queued", "queued", "failed"]
    assert "unreachable" in job_of(base, job)["error"]


def test_interrupted_job_reattaches_instead_of_resubmitting(engine):
    base, _, _, panel = make_project()
    job = post(f"{base}/jobs", {"type": "storyboard_image", "target_id": panel})
    claimed = jobs.claim_next()
    jobs.JobContext(claimed).set_engine_ref("p-before-restart")

    jobs.recover_interrupted()

    assert jobs.run_next_job() == "succeeded"
    assert engine.prompts == []
    assert job_of(base, job)["attempts"] == 2


def test_duplicate_cancel_and_validation():
    base, _, shot, panel = make_project()
    body = {"type": "storyboard_image", "target_id": panel}
    job = post(f"{base}/jobs", body)
    assert client.post(f"{base}/jobs", json=body).status_code == 409
    assert client.post(f"{base}/jobs/{job['id']}/retry").status_code == 409

    assert client.post(f"{base}/jobs/{job['id']}/cancel").json()["status"] == "cancelled"
    assert client.post(f"{base}/jobs/{job['id']}/cancel").status_code == 409
    assert panel_of(base)["status"] == "planned"
    assert jobs.run_next_job() is None

    other = client.post(f"{base}/jobs", json={"type": "shot_video", "target_id": panel})
    assert other.status_code == 404
    bad = client.post(f"{base}/jobs", json={"type": "blender_render", "target_id": shot})
    assert bad.status_code == 422


def test_shot_longer_than_the_model_allows():
    base, scene, shot, _ = make_project()
    client.patch(f"{base}/scenes/{scene}/shots/{shot}", json={"duration_seconds": 30})

    response = client.post(f"{base}/jobs", json={"type": "shot_video", "target_id": shot})
    assert response.status_code == 422
    batch = post(f"{base}/jobs/batch", {"type": "shot_video"})
    assert batch["created"] == []
    assert batch["skipped"][0]["target_id"] == shot


def test_batch_skips_queued_and_finished_targets():
    base, *_ = make_project()
    assert len(post(f"{base}/jobs/batch", {"type": "storyboard_image"})["created"]) == 1
    assert post(f"{base}/jobs/batch", {"type": "storyboard_image"})["created"] == []
    progress = client.get(f"{base}/progress").json()
    assert progress["jobs"] == {"queued": 1}
    assert progress["shots"] == {"total": 1, "with_video": 0}


def test_missing_tool_fails_the_job(monkeypatch):
    monkeypatch.setattr(get_settings(), "blender_path", "no-such-blender")
    base, _, shot, _ = make_project()
    source = upload(base, "shot", shot, "a.blend", b"x").json()["id"]
    job = post(
        f"{base}/jobs",
        {"type": "blender_render", "target_id": shot, "params": {"source_media_id": source}},
    )
    assert jobs.run_next_job() == "failed"
    assert "Cannot run" in job_of(base, job)["error"]


@pytest.mark.skipif(not shutil.which("ffmpeg"), reason="FFmpeg is not installed")
def test_film_assembly_with_audio(tmp_path, monkeypatch):
    # Two sounds with a batch of two, plus music, exercises multi-pass mixing.
    monkeypatch.setattr(assembly, "AUDIO_BATCH", 2)
    base, scene, shot, _ = make_project()
    second = post(
        f"{base}/scenes/{scene}/shots",
        {"shot_number": 2, "title": "Two", "duration_seconds": 2},
    )["id"]

    def make(name, *source):
        target = tmp_path / name
        subprocess.run(
            ["ffmpeg", "-v", "error", "-f", "lavfi", "-i", *source, str(target)], check=True
        )
        return target.read_bytes()

    # One clip is shorter than planned, one is longer and a different size.
    short = make("a.mp4", "color=c=red:s=320x240:d=1")
    long = make("b.mp4", "color=c=blue:s=640x360:d=4")
    tone = make("t.wav", "sine=frequency=440:duration=1")
    assert upload(base, "shot", shot, "a.mp4", short).status_code == 201

    film = {"type": "assemble_film", "target_id": base.rsplit("/", 1)[1]}
    job = post(f"{base}/jobs", film)
    assert jobs.run_next_job() == "failed"
    assert "scene 1 shot 2" in job_of(base, job)["error"]

    assert upload(base, "shot", second, "b.mp4", long).status_code == 201
    assert upload(base, "shot", second, "line.wav", tone).status_code == 201
    assert upload(base, "shot", shot, "hit.wav", tone).status_code == 201
    project = base.rsplit("/", 1)[1]
    assert upload(base, "project", project, "music.wav", tone).status_code == 201
    post(f"{base}/jobs", film)
    assert jobs.run_next_job() == "succeeded", client.get(f"{base}/jobs").json()[0]["error"]

    result = client.get(f"{base}/media", params={"owner_type": "project"}).json()[0]
    path = get_settings().media_root / result["path"]
    report = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration:stream=codec_type,width",
         "-of", "json", str(path)],
        capture_output=True, text=True, check=True,
    )
    info = json.loads(report.stdout)
    assert abs(float(info["format"]["duration"]) - 4) < 0.15
    assert {stream["codec_type"] for stream in info["streams"]} == {"video", "audio"}
    assert info["streams"][0]["width"] == 1280


def test_close_up_reference_asks_for_skin_detail(engine):
    base, *_ = make_project()
    who = post(f"{base}/characters", {"name": "Ama", "visual_prompt": "mole on left cheek"})
    post(f"{base}/jobs", {"type": "character_reference", "target_id": who["id"],
                          "params": {"framing": "close_up"}})
    assert jobs.run_next_job() == "succeeded"
    prompt = engine.prompts[0]["5"]["inputs"]["text"]
    assert "close-up" in prompt and "mole on left cheek" in prompt
    assert engine.prompts[0]["9"]["inputs"]["scale_by"] == 1.5


def test_sdxl_can_still_be_selected(engine, monkeypatch):
    monkeypatch.setattr(get_settings(), "image_engine", "sdxl")
    base, _, _, panel = make_project()
    post(f"{base}/jobs", {"type": "storyboard_image", "target_id": panel})
    assert jobs.run_next_job() == "succeeded"
    assert engine.prompts[0]["1"]["class_type"] == "CheckpointLoaderSimple"
