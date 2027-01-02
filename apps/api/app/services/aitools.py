"""Optional AI tools that each run in their own Python environment.

The desktop app's setup window installs them as <ai_tools_dir>/<tool>/source
and <ai_tools_dir>/<tool>/venv, then writes a .ready marker.
"""

import os
import shutil
from pathlib import Path

from app.core.config import get_settings
from app.services.job_errors import JobError
from app.services.processes import run_tool

NAMES = {
    "lipsync": "Lip sync (MuseTalk)",
    "faceswap": "Face identity (FaceFusion)",
    "expression": "Expression animation (LivePortrait)",
    "voice": "Voice cloning (OpenVoice)",
}


def installed() -> dict[str, bool]:
    root = get_settings().ai_tools_dir
    return {tool: (root / tool / ".ready").is_file() for tool in NAMES}


def locate(tool: str) -> tuple[Path, Path]:
    """The tool's Python and source folder."""
    folder = get_settings().ai_tools_dir / tool
    if not installed()[tool]:
        raise JobError(f"{NAMES[tool]} is not installed. Use Studio > Set up AI tools.")
    scripts = ("Scripts", "python.exe") if os.name == "nt" else ("bin", "python")
    return folder / "venv" / Path(*scripts), folder / "source"


def has_gpu() -> bool:
    return shutil.which("nvidia-smi") is not None


def ffmpeg_folder() -> str:
    found = shutil.which(get_settings().ffmpeg_path)
    if not found:
        raise JobError("FFmpeg is missing. Install FFmpeg or add it to PATH.")
    return str(Path(found).parent)


def run(tool: str, arguments: list[str], check_cancelled) -> None:
    python, source = locate(tool)
    env = os.environ | {
        # These tools print symbols Windows' default code page cannot write,
        # and look for FFmpeg on PATH.
        "PYTHONUTF8": "1",
        # So the log shows where a slow or stuck tool had got to.
        "PYTHONUNBUFFERED": "1",
        "PATH": ffmpeg_folder() + os.pathsep + os.environ.get("PATH", ""),
    }
    if tool == "lipsync":
        # Where setup put its face detector. The voice tool's speech detector
        # only works from the default cache, so this is not set for every tool.
        env["TORCH_HOME"] = str(source / "torch-home")
    run_tool([str(python), *arguments], check_cancelled, cwd=source, env=env,
             log_path=source.parent / "last-run.log")
