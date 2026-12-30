from fastapi import APIRouter

from app.core.config import get_settings
from app.services.comfyui import check_comfyui

router = APIRouter()


@router.get("/health")
async def health():
    settings = get_settings()

    return {
        "status": "healthy",
        "application": settings.app_name,
        "version": settings.app_version,
        "environment": settings.environment,
    }


@router.get("/engines/comfyui/status")
async def comfyui_status():
    return await check_comfyui()
