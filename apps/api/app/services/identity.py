import subprocess
import sys
from pathlib import Path

from app.core.config import get_settings


def _default_facefusion() -> Path:
    root = Path(__file__).resolve().parents[4]
    return root / "third_party" / "FaceFusion"


def generate_identity(job_id: str, reference_path: Path, target_path: Path) -> dict:
    settings = get_settings()
    facefusion = Path(settings.face_source_dir or _default_facefusion())
    python_exe = settings.face_python_exe or sys.executable
    work_dir = settings.data_dir / "identity" / job_id
    output = work_dir / "result.mp4"
    command = [
        python_exe,
        "facefusion.py",
        "headless-run",
        "--source-paths",
        str(reference_path),
        "--target-path",
        str(target_path),
        "--output-path",
        str(output),
        "--processors",
        "face_swapper",
        "--execution-providers",
        "cuda",
    ]
    result = subprocess.run(
        command,
        cwd=str(facefusion),
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        raise RuntimeError(result.stderr.strip() or result.stdout.strip())
    if not output.exists():
        raise RuntimeError("FaceFusion completed without result.mp4.")
    return {"job_id": job_id, "status": "completed", "output_file": str(output)}
