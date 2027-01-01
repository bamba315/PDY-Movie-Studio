import shutil
import uuid
from pathlib import Path

from fastapi import APIRouter, HTTPException, UploadFile
from fastapi.concurrency import run_in_threadpool

from app.core.config import get_settings
from app.services.quality import analyze_quality

router = APIRouter(prefix="/quality", tags=["Quality Validation"])


@router.post("/analyze")
async def quality(video: UploadFile):
    job_id = uuid.uuid4().hex
    work_dir = get_settings().data_dir / "quality" / job_id
    work_dir.mkdir(parents=True, exist_ok=True)
    video_path = work_dir / Path(video.filename or "video.mp4").name
    with video_path.open("wb") as target:
        shutil.copyfileobj(video.file, target)
    try:
        return await run_in_threadpool(analyze_quality, video_path)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
