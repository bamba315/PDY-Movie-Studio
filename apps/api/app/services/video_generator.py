import os
import subprocess
import sys
import threading
import uuid
from pathlib import Path

from app.core.config import get_settings

_jobs: dict[str, dict] = {}
_lock = threading.Lock()


def _job(job_id: str) -> dict:
    with _lock:
        return dict(_jobs[job_id])


def get_job(job_id: str) -> dict | None:
    with _lock:
        job = _jobs.get(job_id)
        return dict(job) if job else None


def _update(job_id: str, **changes) -> None:
    with _lock:
        _jobs[job_id].update(changes)


def _default_generate_py() -> Path:
    repository_root = Path(__file__).resolve().parents[4]
    return repository_root / "third_party" / "Wan2.2" / "generate.py"


def _run_download(python_exe: str, checkpoint_dir: Path) -> str:
    command = [
        python_exe,
        "-m",
        "huggingface_hub.commands.huggingface_cli",
        "download",
        "Wan-AI/Wan2.2-TI2V-5B",
        "--local-dir",
        str(checkpoint_dir),
    ]
    result = subprocess.run(command, capture_output=True, text=True)
    if result.returncode != 0:
        return result.stderr.strip() or result.stdout.strip()
    return ""


def _worker(job_id: str, prompt: str, size: str) -> None:
    settings = get_settings()
    output_dir = settings.data_dir / "videos"
    output_dir.mkdir(parents=True, exist_ok=True)
    output_file = output_dir / f"{job_id}.mp4"

    generate_py = Path(settings.wan_generate_py or _default_generate_py())
    checkpoint_dir = Path(
        settings.wan_checkpoint_dir
        or (generate_py.parent / "Wan2.2-TI2V-5B")
    )
    python_exe = settings.wan_python_exe or sys.executable

    _update(job_id, status="downloading", output_file=str(output_file))
    if not checkpoint_dir.exists() or not any(checkpoint_dir.iterdir()):
        checkpoint_dir.mkdir(parents=True, exist_ok=True)
        download_error = _run_download(python_exe, checkpoint_dir)
        if download_error:
            _update(job_id, status="failed", error=download_error)
            return

    command = [
        python_exe,
        str(generate_py),
        "--task",
        "ti2v-5B",
        "--size",
        size,
        "--ckpt_dir",
        str(checkpoint_dir),
        "--offload_model",
        "True",
        "--convert_model_dtype",
        "--save_file",
        str(output_file),
        "--prompt",
        prompt,
    ]
    _update(job_id, status="running")
    result = subprocess.run(
        command,
        cwd=str(generate_py.parent),
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        error = result.stderr.strip() or result.stdout.strip() or "Wan2.2 failed."
        _update(job_id, status="failed", error=error)
        return
    if not output_file.exists():
        _update(job_id, status="failed", error="Wan2.2 completed without an MP4.")
        return
    _update(job_id, status="completed", output_file=str(output_file))


def start_generation(prompt: str, size: str) -> dict:
    job_id = uuid.uuid4().hex
    with _lock:
        _jobs[job_id] = {
            "job_id": job_id,
            "status": "queued",
            "output_file": "",
            "error": "",
        }
    thread = threading.Thread(
        target=_worker,
        args=(job_id, prompt, size),
        daemon=True,
    )
    thread.start()
    return _job(job_id)
