import shutil
import uuid
from pathlib import Path

from fastapi import APIRouter, HTTPException, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse

from app.core.config import get_settings
from app.services.identity import generate_identity

router = APIRouter(prefix="/identity", tags=["Character Identity"])


@router.post("/generate")
async def identity(reference: UploadFile, target: UploadFile):
    job_id = uuid.uuid4().hex
    work_dir = get_settings().data_dir / "identity" / job_id
    work_dir.mkdir(parents=True, exist_ok=True)
    reference_path = work_dir / Path(reference.filename or "reference.jpg").name
    target_path = work_dir / Path(target.filename or "target.mp4").name
    with reference_path.open("wb") as target_file:
        shutil.copyfileobj(reference.file, target_file)
    with target_path.open("wb") as target_file:
        shutil.copyfileobj(target.file, target_file)
    try:
        return await run_in_threadpool(
            generate_identity, job_id, reference_path, target_path
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@router.get("/file/{job_id}")
async def identity_file(job_id: str):
    output = get_settings().data_dir / "identity" / job_id / "result.mp4"
    if not output.exists():
        raise HTTPException(status_code=404, detail="Identity output not found.")
    return FileResponse(output, media_type="video/mp4")
