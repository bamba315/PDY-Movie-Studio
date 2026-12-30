from typing import Literal

from pydantic import BaseModel, Field


class CharacterCreate(BaseModel):
    name: str = Field(min_length=1, max_length=150)
    role: Literal["protagonist", "antagonist", "supporting", "background"] = "supporting"
    description: str = Field(default="", max_length=5000)
    visual_prompt: str = Field(default="", max_length=10000)
    voice_description: str = Field(default="", max_length=2000)
    voice: str = Field(default="", max_length=60)


class CharacterUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=150)
    role: Literal["protagonist", "antagonist", "supporting", "background"] | None = None
    description: str | None = Field(default=None, max_length=5000)
    visual_prompt: str | None = Field(default=None, max_length=10000)
    voice_description: str | None = Field(default=None, max_length=2000)
    voice: str | None = Field(default=None, max_length=60)
