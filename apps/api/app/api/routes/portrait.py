import shutil
import uuid
from pathlib import Path

from fastapi import APIRouter, HTTPException, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse

from app.core.config import get_settings
from app.services.portrait import generate_portrait

router = APIRouter(prefix="/portrait", tags=["Portrait Animation"])


@router.post("/generate")
async def portrait(source: UploadFile, driving: UploadFile):
    job_id = uuid.uuid4().hex
    work_dir = get_settings().data_dir / "portrait" / job_id
    work_dir.mkdir(parents=True, exist_ok=True)
    source_path = work_dir / Path(source.filename or "source.jpg").name
    driving_path = work_dir / Path(driving.filename or "driving.mp4").name
    with source_path.open("wb") as target:
        shutil.copyfileobj(source.file, target)
    with driving_path.open("wb") as target:
        shutil.copyfileobj(driving.file, target)
    try:
        return await run_in_threadpool(
            generate_portrait, job_id, source_path, driving_path
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@router.get("/file/{job_id}")
async def portrait_file(job_id: str):
    output = get_settings().data_dir / "portrait" / job_id / "result.mp4"
    if not output.exists():
        raise HTTPException(status_code=404, detail="Portrait output not found.")
    return FileResponse(output, media_type="video/mp4")
