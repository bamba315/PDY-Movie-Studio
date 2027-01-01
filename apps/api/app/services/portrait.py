import os
import subprocess
import sys
from pathlib import Path

from app.core.config import get_settings


def _default_portrait() -> Path:
    root = Path(__file__).resolve().parents[4]
    return root / "third_party" / "LivePortrait"


def _run_hf(python_exe: str, repo: str, local_dir: Path) -> None:
    command = [
        python_exe,
        "-m",
        "huggingface_hub.commands.huggingface_cli",
        "download",
        repo,
        "--local-dir",
        str(local_dir),
        "--exclude",
        "*.git*",
        "README.md",
        "docs",
    ]
    result = subprocess.run(command, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(result.stderr.strip() or result.stdout.strip())


def generate_portrait(job_id: str, source_path: Path, driving_path: Path) -> dict:
    settings = get_settings()
    portrait = Path(settings.portrait_source_dir or _default_portrait())
    python_exe = settings.portrait_python_exe or sys.executable
    weights = portrait / "pretrained_weights"
    if not weights.exists():
        _run_hf(python_exe, "KlingTeam/LivePortrait", weights)
    work_dir = settings.data_dir / "portrait" / job_id
    output_dir = work_dir / "output"
    output_dir.mkdir(parents=True, exist_ok=True)
    ffmpeg_result = subprocess.run(
        [
            python_exe,
            "-c",
            "import imageio_ffmpeg,os; print(os.path.dirname(imageio_ffmpeg.get_ffmpeg_exe()))",
        ],
        capture_output=True,
        text=True,
    )
    if ffmpeg_result.returncode != 0:
        raise RuntimeError(ffmpeg_result.stderr.strip() or "FFmpeg lookup failed.")
    env = os.environ.copy()
    env["PATH"] = ffmpeg_result.stdout.strip() + os.pathsep + env.get("PATH", "")
    command = [
        python_exe,
        "inference.py",
        "-s",
        str(source_path),
        "-d",
        str(driving_path),
        "-o",
        str(output_dir),
        "--flag_crop_driving_video",
        "--flag_use_half_precision",
    ]
    result = subprocess.run(
        command,
        cwd=str(portrait),
        capture_output=True,
        text=True,
        env=env,
    )
    if result.returncode != 0:
        raise RuntimeError(result.stderr.strip() or result.stdout.strip())
    candidates = [
        path
        for path in output_dir.glob("*.mp4")
        if "_concat" not in path.name
    ]
    if not candidates:
        raise RuntimeError("LivePortrait completed without an MP4.")
    final = work_dir / "result.mp4"
    candidates[0].replace(final)
    return {"job_id": job_id, "status": "completed", "output_file": str(final)}
