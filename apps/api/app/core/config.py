from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

API_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    app_name: str = "PDY Movie Studio API"
    app_version: str = "0.1.0"
    environment: str = "development"

    api_prefix: str = "/api/v1"

    cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000"

    # Storage
    database_path: Path = API_ROOT / "data" / "pdy_movies.db"
    media_root: Path = API_ROOT / "data" / "media"
    max_upload_mb: int = 500

    # Job queue
    worker_enabled: bool = True
    worker_poll_seconds: float = 2.0
    job_max_attempts: int = 3
    job_retry_delay_seconds: float = 30.0

    # ComfyUI
    comfyui_base_url: str = "http://127.0.0.1:8188"
    comfyui_job_timeout_seconds: int = 3600
    comfyui_workflow_dir: Path = API_ROOT / "app" / "workflows"
    comfyui_image_checkpoint: str = "sd_xl_base_1.0.safetensors"
    comfyui_video_model: str = "wan2.2_ti2v_5B_fp16.safetensors"
    comfyui_video_text_encoder: str = "umt5_xxl_fp8_e4m3fn_scaled.safetensors"
    comfyui_video_vae: str = "wan2.2_vae.safetensors"
    video_max_seconds: int = 5
    video_fps: int = 24

    # Local tools
    ffmpeg_path: str = "ffmpeg"
    blender_path: str = "blender"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def allowed_origins(self) -> list[str]:
        return [
            origin.strip()
            for origin in self.cors_origins.split(",")
            if origin.strip()
        ]


@lru_cache
def get_settings() -> Settings:
    return Settings()
