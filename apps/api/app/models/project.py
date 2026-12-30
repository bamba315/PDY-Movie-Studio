from datetime import datetime
from pydantic import BaseModel, Field

class ProjectCreate(BaseModel):
    title: str = Field(min_length=1, max_length=150)
    description: str = Field(default="", max_length=5000)
    genre: str = Field(default="", max_length=80)

class ProjectResponse(BaseModel):
    id: str
    title: str
    description: str
    genre: str
    status: str
    created_at: datetime
    updated_at: datetime
