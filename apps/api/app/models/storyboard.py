from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


StoryboardStatus = Literal["planned", "approved", "generating", "ready", "failed"]


class StoryboardCreate(BaseModel):
    shot_id: str
    panel_number: int = Field(ge=1)
    title: str = Field(min_length=1, max_length=160)
    description: str = Field(default="", max_length=5000)
    visual_prompt: str = Field(default="", max_length=10000)
    camera_framing: str = Field(default="", max_length=300)
    image_path: str | None = None


class StoryboardUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    panel_number: int | None = Field(default=None, ge=1)
    title: str | None = Field(default=None, min_length=1, max_length=160)
    description: str | None = Field(default=None, max_length=5000)
    visual_prompt: str | None = Field(default=None, max_length=10000)
    camera_framing: str | None = Field(default=None, max_length=300)
    image_path: str | None = None
    status: StoryboardStatus | None = None
