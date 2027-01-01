from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "PDY Movie Studio API"
    app_version: str = "0.1.0"
    environment: str = "development"

    api_prefix: str = "/api/v1"

    comfyui_base_url: str = "http://127.0.0.1:8188"

    cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000"

    wan_generate_py: str = ""
    wan_python_exe: str = ""
    wan_checkpoint_dir: str = ""
    pdy_data_dir: str = ""
    director_python_exe: str = ""
    director_model_dir: str = ""
    beat_python_exe: str = ""
    muse_python_exe: str = ""
    muse_source_dir: str = ""
    portrait_python_exe: str = ""
    portrait_source_dir: str = ""
    face_python_exe: str = ""
    face_source_dir: str = ""
    voice_python_exe: str = ""
    voice_source_dir: str = ""
    quality_python_exe: str = ""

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

    @property
    def data_dir(self) -> Path:
        if self.pdy_data_dir:
            return Path(self.pdy_data_dir).expanduser()
        local_app_data = Path.home() / "AppData" / "Local"
        return local_app_data / "PDY Movie Studio" / "data"


@lru_cache
def get_settings() -> Settings:
    return Settings()
