from datetime import datetime
from typing import Literal

from pydantic import BaseModel, Field

class ProjectCreate(BaseModel):
    title: str = Field(min_length=1, max_length=150)
    description: str = Field(default="", max_length=5000)
    genre: str = Field(default="", max_length=80)
    visual_style: Literal["", "3d", "anime", "painted", "realistic"] = ""
    video_engine: Literal["wan", "ltx"] = "wan"

class ProjectResponse(BaseModel):
    id: str
    title: str
    description: str
    genre: str
    status: str
    created_at: datetime
    updated_at: datetime
