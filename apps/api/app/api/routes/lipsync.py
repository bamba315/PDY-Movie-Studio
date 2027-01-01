import shutil
import uuid
from pathlib import Path

from fastapi import APIRouter, HTTPException, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse

from app.core.config import get_settings
from app.services.lipsync import generate_lipsync

router = APIRouter(prefix="/lipsync", tags=["Lip Sync"])


@router.post("/generate")
async def lipsync(video: UploadFile, audio: UploadFile):
    job_id = uuid.uuid4().hex
    work_dir = get_settings().data_dir / "lipsync" / job_id
    work_dir.mkdir(parents=True, exist_ok=True)
    video_path = work_dir / (Path(video.filename or "video.mp4").name)
    audio_path = work_dir / (Path(audio.filename or "audio.wav").name)
    with video_path.open("wb") as target:
        shutil.copyfileobj(video.file, target)
    with audio_path.open("wb") as target:
        shutil.copyfileobj(audio.file, target)
    try:
        output = await run_in_threadpool(generate_lipsync, job_id, video_path, audio_path)
        return output
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@router.get("/file/{job_id}")
async def lipsync_file(job_id: str):
    output = get_settings().data_dir / "lipsync" / job_id / "result.mp4"
    if not output.exists():
        raise HTTPException(status_code=404, detail="Lip-sync output not found.")
    return FileResponse(output, media_type="video/mp4")
