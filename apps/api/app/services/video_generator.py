import os
import subprocess
import sys
import threading
import uuid
from pathlib import Path

from app.core.config import get_settings
from app.services.video_job_database import (
    get_job as db_get_job,
    initialize,
    insert_job,
    resumable_jobs,
    update_job,
)

def get_job(job_id: str) -> dict | None:
    return db_get_job(job_id)


def _update(job_id: str, **changes) -> None:
    update_job(job_id, **changes)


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


def _mux_music(
    output_file: Path,
    music_file: Path,
    start_seconds: float,
    python_exe: str,
) -> None:
    ffmpeg_result = subprocess.run(
        [
            python_exe,
            "-c",
            "import imageio_ffmpeg; print(imageio_ffmpeg.get_ffmpeg_exe())",
        ],
        capture_output=True,
        text=True,
    )
    if ffmpeg_result.returncode != 0:
        raise RuntimeError(ffmpeg_result.stderr.strip() or "FFmpeg lookup failed.")
    ffmpeg_exe = ffmpeg_result.stdout.strip()
    mux_file = output_file.with_suffix(".mux.mp4")
    command = [
        ffmpeg_exe,
        "-y",
        "-stream_loop",
        "-1",
        "-ss",
        str(start_seconds),
        "-i",
        str(music_file),
        "-i",
        str(output_file),
        "-t",
        "5",
        "-map",
        "1:v",
        "-map",
        "0:a",
        "-c:v",
        "copy",
        "-c:a",
        "aac",
        "-shortest",
        str(mux_file),
    ]
    result = subprocess.run(command, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(result.stderr.strip() or result.stdout.strip())
    mux_file.replace(output_file)


def _worker(
    job_id: str,
    prompt: str,
    size: str,
    music_identifier: str,
    music_file_name: str,
    music_start_seconds: float,
) -> None:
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
    # A marker, not "the folder has files": an interrupted download must resume.
    complete = checkpoint_dir / ".download-complete"
    if not complete.exists():
        checkpoint_dir.mkdir(parents=True, exist_ok=True)
        download_error = _run_download(python_exe, checkpoint_dir)
        if download_error:
            _update(job_id, status="failed", error=download_error)
            return
        complete.touch()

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
    if music_identifier and music_file_name:
        music_file = (
            settings.data_dir
            / "music"
            / music_identifier
            / Path(music_file_name).name
        )
        if not music_file.exists():
            _update(job_id, status="failed", error="Selected music file is missing.")
            return
        try:
            _mux_music(output_file, music_file, music_start_seconds, python_exe)
        except Exception as exc:
            _update(job_id, status="failed", error=str(exc))
            return
    _update(job_id, status="completed", output_file=str(output_file))


def start_generation(
    prompt: str,
    size: str,
    music_identifier: str = "",
    music_file_name: str = "",
    music_start_seconds: float = 0,
) -> dict:
    job_id = uuid.uuid4().hex
    insert_job(
        job_id,
        prompt,
        size,
        music_identifier,
        music_file_name,
        music_start_seconds,
    )
    thread = threading.Thread(
        target=_worker,
        args=(
            job_id,
            prompt,
            size,
            music_identifier,
            music_file_name,
            music_start_seconds,
        ),
        daemon=True,
    )
    thread.start()
    return get_job(job_id) or {}


def initialize_video_jobs() -> None:
    initialize()


def resume_pending_jobs() -> None:
    for job in resumable_jobs():
        update_job(job["job_id"], status="queued")
        thread = threading.Thread(
            target=_worker,
            args=(
                job["job_id"],
                job["prompt"],
                job["size"],
                job["music_identifier"],
                job["music_file_name"],
                job["music_start_seconds"],
            ),
            daemon=True,
        )
        thread.start()
