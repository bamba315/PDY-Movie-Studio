from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

CueKind = Literal["dialogue", "sfx", "music"]


class CueFields(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    shot_id: str | None = None
    character_id: str | None = None
    lyrics: str = Field(default="", max_length=10000)
    voice: str = Field(default="", max_length=60)
    speed: float = Field(default=1.0, ge=0.5, le=2.0)
    seconds: float | None = Field(default=None, ge=1, le=600)
    bpm: int | None = Field(default=None, ge=40, le=240)
    start_offset: float = Field(default=0.0, ge=0, le=3600)
    volume: float | None = Field(default=None, ge=0, le=2)


class CueCreate(CueFields):
    kind: CueKind
    text: str = Field(min_length=1, max_length=2000)


class CueUpdate(CueFields):
    text: str | None = Field(default=None, min_length=1, max_length=2000)
    lyrics: str | None = Field(default=None, max_length=10000)
    voice: str | None = Field(default=None, max_length=60)
    speed: float | None = Field(default=None, ge=0.5, le=2.0)
    start_offset: float | None = Field(default=None, ge=0, le=3600)
