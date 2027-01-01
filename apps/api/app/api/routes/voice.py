import shutil
import uuid
from pathlib import Path

from fastapi import APIRouter, Form, HTTPException, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse

from app.core.config import get_settings
from app.services.voice import generate_voice

router = APIRouter(prefix="/voice", tags=["Voice Cloning"])


@router.post("/generate")
async def voice(text: str = Form(...), reference: UploadFile = ...):
    job_id = uuid.uuid4().hex
    work_dir = get_settings().data_dir / "voice" / job_id
    work_dir.mkdir(parents=True, exist_ok=True)
    reference_path = work_dir / Path(reference.filename or "reference.wav").name
    with reference_path.open("wb") as target:
        shutil.copyfileobj(reference.file, target)
    try:
        return await run_in_threadpool(
            generate_voice, job_id, text, reference_path
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@router.get("/file/{job_id}")
async def voice_file(job_id: str):
    output = get_settings().data_dir / "voice" / job_id / "result.wav"
    if not output.exists():
        raise HTTPException(status_code=404, detail="Voice output not found.")
    return FileResponse(output, media_type="audio/wav")
