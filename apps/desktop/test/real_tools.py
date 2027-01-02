"""Runs each installed character tool once through the studio's own job queue (CI only).

Uses the sample face, performance and voice that ship with the tools, on the processor.
"""

import os
import subprocess
import sys
import time
from pathlib import Path

import httpx

root = Path(sys.argv[1]) / "tools"
work = Path(sys.argv[2])
api = httpx.Client(base_url="http://127.0.0.1:8765/api/v1", timeout=60)


def send(path, body):
    response = api.post(path, json=body)
    response.raise_for_status()
    return response.json()


def upload(base, owner_type, owner, path: Path):
    response = api.post(
        f"{base}/media", params={"owner_type": owner_type, "owner_id": owner, "filename": path.name},
        content=path.read_bytes(), headers={"Content-Type": "application/octet-stream"},
    )
    response.raise_for_status()


def clip(source: Path, name: str) -> Path:
    target = work / name
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(source), "-t", "1", "-an", "-r", "24",
                    str(target)], check=True)
    return target


examples = root / "expression" / "source" / "assets" / "examples"
take = clip(examples / "driving" / "d0.mp4", "take.mp4")
performance = clip(examples / "driving" / "d3.mp4", "performance.mp4")
face = examples / "source" / "s1.jpg"
voice = root / "voice" / "source" / "resources" / "example_reference.mp3"
# One second of speech: lip sync draws a frame for every moment of it.
speech = work / "speech.wav"
subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(voice), "-t", "1", str(speech)], check=True)

base = f"/projects/{send('/projects', {'title': 'Tools check'})['id']}"
scene = send(f"{base}/scenes", {"scene_number": 1, "title": "S"})["id"]
ama = send(f"{base}/characters", {"name": "Ama"})["id"]
for sample in (face, voice, performance):
    upload(base, "character", ama, sample)

failed = []
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
wanted = os.environ.get("TOOL_JOBS", "face_swap,expression,clone_voice,lip_sync").split(",")
for number, job_type in enumerate(wanted, 1):
    # A fresh shot each time, so one failure does not decide the next.
    shot = send(f"{base}/scenes/{scene}/shots", {"shot_number": number, "title": "Ama speaks"})["id"]
    upload(base, "shot", shot, take)
    cue = send(f"{base}/cues", {"kind": "dialogue", "text": "Good morning. The harbour is quiet today.",
                                "shot_id": shot, "character_id": ama})["id"]
    if job_type == "lip_sync":
        upload(base, "cue", cue, speech)
    target = cue if job_type == "clone_voice" else shot
    started = time.time()
    job = send(f"{base}/jobs", {"type": job_type, "target_id": target})
    while job["status"] in ("queued", "running"):
        time.sleep(10)
        job = api.get(f"{base}/jobs/{job['id']}").json()
        if time.time() - started > 1200:
            send(f"{base}/jobs/{job['id']}/cancel", {})
            job = {**job, "status": "timed out", "error": "Took more than 20 minutes"}
    print(f"{job_type}: {job['status']} after {time.time() - started:.0f}s", flush=True)
    if job["status"] != "succeeded":
        print(job["error"], flush=True)
        failed.append(job_type)
    tool = {"face_swap": "faceswap", "lip_sync": "lipsync", "clone_voice": "voice"}.get(job_type, job_type)
    log = root / tool / "last-run.log"
    if log.is_file():
        print(f"--- {tool} output ---", log.read_text(errors="replace")[-3000:], "---", sep="\n", flush=True)

sys.exit(1 if failed else 0)
