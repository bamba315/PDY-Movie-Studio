from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from app.services.video_generator import get_job, start_generation

router = APIRouter(prefix="/videos", tags=["Video Generation"])


class GenerateVideoRequest(BaseModel):
    prompt: str = Field(min_length=1, max_length=5000)
    size: str = Field(default="1280*704", pattern=r"^(1280\*704|832\*480)$")
    music_identifier: str = ""
    music_file_name: str = ""
    music_start_seconds: float = Field(default=0, ge=0)


@router.post("/generate", status_code=202)
async def generate_video(payload: GenerateVideoRequest):
    return start_generation(
        payload.prompt,
        payload.size,
        payload.music_identifier,
        payload.music_file_name,
        payload.music_start_seconds,
    )


@router.get("/jobs/{job_id}")
async def video_job(job_id: str):
    job = get_job(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Video job not found.")
    return job


@router.get("/jobs/{job_id}/file")
async def video_file(job_id: str):
    job = get_job(job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="Video job not found.")
    if job["status"] != "completed":
        raise HTTPException(status_code=409, detail="Video generation is not complete.")
    return FileResponse(job["output_file"], media_type="video/mp4")
