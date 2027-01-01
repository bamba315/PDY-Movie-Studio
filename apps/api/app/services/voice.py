import subprocess
import sys
from pathlib import Path

from app.core.config import get_settings

RUNNER = """import sys,torch
from openvoice.api import BaseSpeakerTTS,ToneColorConverter
from openvoice import se_extractor
source,reference,text,output=sys.argv[1:]
device='cuda' if torch.cuda.is_available() else 'cpu'
base=f'{source}/checkpoints/base_speakers/EN'
converter=f'{source}/checkpoints/converter'
tts=BaseSpeakerTTS(f'{base}/config.json',device=device)
tts.load_ckpt(f'{base}/checkpoint.pth')
tone=ToneColorConverter(f'{converter}/config.json',device=device,enable_watermark=False)
tone.load_ckpt(f'{converter}/checkpoint.pth')
source_se=torch.load(f'{base}/en_default_se.pth',map_location=device)
target_se,_=se_extractor.get_se(reference,tone,target_dir=f'{source}/processed',vad=True)
tmp=f'{source}/processed/tmp.wav'
tts.tts(text,tmp,speaker='default',language='English')
tone.convert(tmp,source_se,target_se,output_path=output,message='@MyShell')
"""


def _default_openvoice() -> Path:
    root = Path(__file__).resolve().parents[4]
    return root / "third_party" / "OpenVoice"


def _ensure_checkpoints(source: Path) -> None:
    required = source / "checkpoints" / "base_speakers" / "EN" / "checkpoint.pth"
    if required.exists():
        return
    import httpx
    import zipfile
    from io import BytesIO

    url = "https://myshell-public-repo-host.s3.amazonaws.com/openvoice/checkpoints_1226.zip"
    response = httpx.get(url, timeout=300, follow_redirects=True)
    response.raise_for_status()
    with zipfile.ZipFile(BytesIO(response.content)) as archive:
        archive.extractall(source)


def generate_voice(job_id: str, text: str, reference_path: Path) -> dict:
    settings = get_settings()
    source = Path(settings.voice_source_dir or _default_openvoice())
    python_exe = settings.voice_python_exe or sys.executable
    _ensure_checkpoints(source)
    work_dir = settings.data_dir / "voice" / job_id
    output = work_dir / "result.wav"
    result = subprocess.run(
        [python_exe, "-c", RUNNER, str(source), str(reference_path), text, str(output)],
        cwd=str(source),
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        raise RuntimeError(result.stderr.strip() or result.stdout.strip())
    if not output.exists():
        raise RuntimeError("OpenVoice completed without result.wav.")
    return {"job_id": job_id, "status": "completed", "output_file": str(output)}
