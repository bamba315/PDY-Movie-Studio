from fastapi import APIRouter, HTTPException
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, Field

from app.services.music import analyze_music, download_music, search_music

router = APIRouter(prefix="/music", tags=["Music"])


class SearchRequest(BaseModel):
    query: str = Field(min_length=1, max_length=500)


class DownloadRequest(BaseModel):
    identifier: str = Field(min_length=1, max_length=300)
    file_name: str = Field(default="", max_length=500)


class AnalyzeRequest(BaseModel):
    identifier: str = Field(min_length=1, max_length=300)
    file_name: str = Field(min_length=1, max_length=500)


@router.post("/search")
async def search(payload: SearchRequest):
    try:
        return await run_in_threadpool(search_music, payload.query)
    except Exception as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc


@router.post("/download")
async def download(payload: DownloadRequest):
    try:
        return await run_in_threadpool(
            download_music, payload.identifier, payload.file_name
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc


@router.post("/analyze")
async def analyze(payload: AnalyzeRequest):
    try:
        return await run_in_threadpool(
            analyze_music, payload.identifier, payload.file_name
        )
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
