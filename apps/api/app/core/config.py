from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic_settings import BaseSettings, SettingsConfigDict

API_ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    app_name: str = "PDY Movie Studio API"
    app_version: str = "0.1.0"
    environment: str = "development"

    api_prefix: str = "/api/v1"
    static_dir: Path | None = None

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
    # "z_image" (Z-Image Turbo, finer detail) or "sdxl".
    image_engine: Literal["z_image", "sdxl"] = "z_image"
    comfyui_image_model: str = "z_image_turbo_bf16.safetensors"
    comfyui_image_text_encoder: str = "qwen_3_4b.safetensors"
    comfyui_image_vae: str = "ae.safetensors"
    image_detail_scale: float = 1.5
    # Storyboard images of characters who have a reference picture.
    character_references: bool = True
    comfyui_reference_model: str = "flux-2-klein-4b-fp8.safetensors"
    comfyui_reference_vae: str = "flux2-vae.safetensors"
    comfyui_upscale_model: str = "RealESRGAN_x2plus.pth"

    # LTX-2.5: video with synchronised sound.
    ltx_model: str = "ltx-2.5-22b-distilled-transformer-comfy-int8-convrot.safetensors"
    ltx_text_encoder: str = "gemma4-12b-with-proj-ltx-2.5-comfy-int8-convrot.safetensors"
    ltx_video_vae: str = "ltx-2.5-video-vae-bf16.safetensors"
    ltx_audio_vae: str = "ltx-2.5-audio-vae-bf16.safetensors"
    ltx_upscaler: str = "ltx-2.5-latent-spatial-upscaler-x2-bf16-1.0.safetensors"

    # Story writing: a language model served by Ollama.
    ollama_base_url: str = "http://127.0.0.1:11434"
    ollama_model: str = "gemma4:12b"
    ollama_timeout_seconds: int = 900
    comfyui_image_checkpoint: str = "sd_xl_base_1.0.safetensors"
    comfyui_video_model: str = "wan2.2_ti2v_5B_fp16.safetensors"
    comfyui_video_text_encoder: str = "umt5_xxl_fp8_e4m3fn_scaled.safetensors"
    comfyui_video_vae: str = "wan2.2_vae.safetensors"
    video_max_seconds: int = 5
    video_fps: int = 24

    comfyui_music_model: str = "acestep_v1.5_turbo.safetensors"
    comfyui_music_text_encoder_1: str = "qwen_0.6b_ace15.safetensors"
    comfyui_music_text_encoder_2: str = "qwen_4b_ace15.safetensors"
    comfyui_music_vae: str = "ace_1.5_vae.safetensors"
    comfyui_sfx_checkpoint: str = "stable_audio_3_medium.safetensors"
    comfyui_sfx_text_encoder: str = "t5gemma_b_b_ul2.safetensors"

    # Speech (Kokoro, runs on the CPU inside the API process)
    kokoro_model_path: Path = API_ROOT / "data" / "models" / "kokoro-v1.0.onnx"
    kokoro_voices_path: Path = API_ROOT / "data" / "models" / "voices-v1.0.bin"
    default_voice: str = "af_heart"

    # Optional character tools (lip sync, faces, voices); the desktop app installs them here.
    ai_tools_dir: Path = API_ROOT / "data" / "tools"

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
