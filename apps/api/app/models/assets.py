from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

AssetKind = Literal["location", "prop", "vehicle", "other"]
AssetStatus = Literal["planned", "in_progress", "ready", "approved"]


class AssetCreate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    kind: AssetKind
    name: str = Field(min_length=1, max_length=150)
    description: str = Field(default="", max_length=5000)
    visual_prompt: str = Field(default="", max_length=10000)


class AssetUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    kind: AssetKind | None = None
    name: str | None = Field(default=None, min_length=1, max_length=150)
    description: str | None = Field(default=None, max_length=5000)
    visual_prompt: str | None = Field(default=None, max_length=10000)
    status: AssetStatus | None = None
