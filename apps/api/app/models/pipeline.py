from pydantic import BaseModel, Field

class ScreenplayUpdate(BaseModel):
    content: str = Field(max_length=1000000)

class SceneCreate(BaseModel):
    scene_number: int = Field(ge=1)
    title: str = Field(min_length=1, max_length=200)
    location: str = Field(default="", max_length=200)
    summary: str = Field(default="", max_length=5000)
    duration_seconds: int | None = Field(default=None, ge=1)

class SceneUpdate(BaseModel):
    scene_number: int | None = Field(default=None, ge=1)
    title: str | None = Field(default=None, min_length=1, max_length=200)
    location: str | None = Field(default=None, max_length=200)
    summary: str | None = Field(default=None, max_length=5000)
    duration_seconds: int | None = Field(default=None, ge=1)
