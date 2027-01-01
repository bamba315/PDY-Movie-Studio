from fastapi import APIRouter, HTTPException
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, Field

from app.services.director import create_movie_plan

router = APIRouter(prefix="/director", tags=["Movie Director"])


class DirectorRequest(BaseModel):
    request: str = Field(min_length=1, max_length=10000)


@router.post("/plan")
async def director_plan(payload: DirectorRequest):
    try:
        return await run_in_threadpool(create_movie_plan, payload.request)
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
