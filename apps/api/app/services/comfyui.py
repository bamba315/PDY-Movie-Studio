import httpx

from app.core.config import get_settings


async def check_comfyui() -> dict:
    settings = get_settings()
    url = f"{settings.comfyui_base_url.rstrip('/')}/system_stats"

    try:
        async with httpx.AsyncClient(timeout=5.0) as client:
            response = await client.get(url)
            response.raise_for_status()

        return {
            "name": "ComfyUI",
            "connected": True,
            "url": settings.comfyui_base_url,
            "message": "ComfyUI is responding.",
        }

    except httpx.HTTPError as exc:
        return {
            "name": "ComfyUI",
            "connected": False,
            "url": settings.comfyui_base_url,
            "message": f"ComfyUI is unavailable: {type(exc).__name__}",
        }
