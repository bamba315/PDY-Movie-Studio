from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


ShotStatus = Literal["planned", "queued", "generating", "completed", "failed"]


class ShotCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    shot_number: int = Field(ge=1)
    title: str = Field(min_length=1, max_length=200)
    description: str = Field(default="", max_length=5000)
    camera_angle: str = Field(default="", max_length=300)
    visual_prompt: str = Field(default="", max_length=10000)
    duration_seconds: int | None = Field(default=None, ge=1)


class ShotReorder(BaseModel):
    model_config = ConfigDict(extra="forbid")

    shot_ids: list[str] = Field(min_length=1, max_length=2000)


class ShotUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    shot_number: int | None = Field(default=None, ge=1)
    title: str | None = Field(default=None, min_length=1, max_length=200)
    description: str | None = Field(default=None, max_length=5000)
    camera_angle: str | None = Field(default=None, max_length=300)
    visual_prompt: str | None = Field(default=None, max_length=10000)
    duration_seconds: int | None = Field(default=None, ge=1)
    status: ShotStatus | None = None
