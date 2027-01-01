import subprocess
import sys
from pathlib import Path

from app.core.config import get_settings


def _default_musetalk() -> Path:
    root = Path(__file__).resolve().parents[4]
    return root / "third_party" / "MuseTalk"


def _run_hf(python_exe: str, repo: str, local_dir: Path, include: list[str] | None = None) -> None:
    command = [
        python_exe,
        "-m",
        "huggingface_hub.commands.huggingface_cli",
        "download",
        repo,
        "--local-dir",
        str(local_dir),
    ]
    if include:
        command.append("--include")
        command.extend(include)
    result = subprocess.run(command, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(result.stderr.strip() or result.stdout.strip())


def _ensure_weights(muse: Path, python_exe: str) -> None:
    models = muse / "models"
    required = [
        models / "musetalkV15" / "unet.pth",
        models / "musetalkV15" / "musetalk.json",
        models / "whisper" / "pytorch_model.bin",
        models / "dwpose" / "dw-ll_ucoco_384.pth",
        models / "face-parse-bisent" / "79999_iter.pth",
        models / "syncnet" / "latentsync_syncnet.pt",
        models / "sd-vae" / "diffusion_pytorch_model.bin",
    ]
    if all(path.exists() for path in required):
        return
    _run_hf(python_exe, "TMElyralab/MuseTalk", models)
    _run_hf(
        python_exe,
        "stabilityai/sd-vae-ft-mse",
        models / "sd-vae",
        ["config.json", "diffusion_pytorch_model.bin"],
    )
    _run_hf(
        python_exe,
        "openai/whisper-tiny",
        models / "whisper",
        ["config.json", "pytorch_model.bin", "preprocessor_config.json"],
    )
    _run_hf(
        python_exe,
        "yzd-v/DWPose",
        models / "dwpose",
        ["dw-ll_ucoco_384.pth"],
    )
    _run_hf(
        python_exe,
        "ByteDance/LatentSync",
        models / "syncnet",
        ["latentsync_syncnet.pt"],
    )
    _run_hf(
        python_exe,
        "ManyOtherFunctions/face-parse-bisent",
        models / "face-parse-bisent",
        ["79999_iter.pth", "resnet18-5c106cde.pth"],
    )


def generate_lipsync(job_id: str, video_path: Path, audio_path: Path) -> dict:
    settings = get_settings()
    muse = Path(settings.muse_source_dir or _default_musetalk())
    python_exe = settings.muse_python_exe or sys.executable
    _ensure_weights(muse, python_exe)
    work_dir = settings.data_dir / "lipsync" / job_id
    result_dir = work_dir / "results"
    result_dir.mkdir(parents=True, exist_ok=True)
    config = work_dir / "inference.yaml"
    config.write_text(
        f'task_0:\n  video_path: "{video_path.as_posix()}"\n'
        f'  audio_path: "{audio_path.as_posix()}"\n',
        encoding="utf-8",
    )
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
    command = [
        python_exe,
        "-m",
        "scripts.inference",
        "--inference_config",
        str(config),
        "--result_dir",
        str(result_dir),
        "--unet_model_path",
        str(muse / "models" / "musetalkV15" / "unet.pth"),
        "--unet_config",
        str(muse / "models" / "musetalkV15" / "musetalk.json"),
        "--whisper_dir",
        str(muse / "models" / "whisper"),
        "--version",
        "v15",
        "--ffmpeg_path",
        ffmpeg_result.stdout.strip(),
        "--output_vid_name",
        "result.mp4",
    ]
    result = subprocess.run(command, cwd=str(muse), capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(result.stderr.strip() or result.stdout.strip())
    output = result_dir / "v15" / "result.mp4"
    if not output.exists():
        raise RuntimeError("MuseTalk completed without result.mp4.")
    final = work_dir / "result.mp4"
    output.replace(final)
    return {"job_id": job_id, "status": "completed", "output_file": str(final)}
