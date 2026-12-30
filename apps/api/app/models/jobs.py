from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

JobType = Literal[
    "character_reference",
    "asset_reference",
    "storyboard_image",
    "shot_video",
    "blender_render",
    "assemble_film",
    "cue_audio",
]


class JobParams(BaseModel):
    model_config = ConfigDict(extra="forbid")

    seed: int | None = Field(default=None, ge=0, le=2**53)
    width: int | None = Field(default=None, ge=256, le=2048, multiple_of=16)
    height: int | None = Field(default=None, ge=256, le=2048, multiple_of=16)
    steps: int | None = Field(default=None, ge=1, le=150)
    style: str | None = Field(default=None, max_length=1000)
    negative_prompt: str | None = Field(default=None, max_length=5000)
    # Character references only.
    framing: Literal["full_body", "close_up"] | None = None
    # Blender
    source_media_id: str | None = None
    frame_start: int | None = Field(default=None, ge=0, le=1_000_000)
    frame_end: int | None = Field(default=None, ge=0, le=1_000_000)
    # Film assembly
    allow_missing: bool = False


class JobCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: JobType
    target_id: str
    params: JobParams = Field(default_factory=JobParams)


class BatchCreate(BaseModel):
    """Queue every target of one type that has no output yet."""

    model_config = ConfigDict(extra="forbid")

    type: Literal[
        "character_reference", "asset_reference", "storyboard_image", "shot_video", "cue_audio"
    ]
    params: JobParams = Field(default_factory=JobParams)


class ProjectUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    title: str | None = Field(default=None, min_length=1, max_length=150)
    description: str | None = Field(default=None, max_length=5000)
    genre: str | None = Field(default=None, max_length=80)
    status: Literal["draft", "in_production", "completed", "archived"] | None = None
