from app.api.routes.pipeline import router as pipeline_router
from app.services.pipeline_database import initialize_pipeline_database
from app.api.routes.projects import router as projects_router
from app.services.project_database import initialize_database
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.core.config import get_settings
from app.api.routes.system import router as system_router

settings = get_settings()

app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="Backend API for PDY Movie Studio.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
)

app.include_router(
    system_router,
    prefix=settings.api_prefix,
    tags=["System"],
)


@app.get("/")
async def root():
    return {
        "application": settings.app_name,
        "version": settings.app_version,
        "message": "PDY Movie Studio API is running.",
        "documentation": "/docs",
    }


# Project management API
initialize_database()
app.include_router(projects_router, prefix=settings.api_prefix)



initialize_pipeline_database()
app.include_router(pipeline_router, prefix=settings.api_prefix)

from app.api.routes.characters import router as characters_router
from app.services.character_database import initialize_character_database

initialize_character_database()
app.include_router(characters_router, prefix=settings.api_prefix)


# Shot Planning
from app.api.routes.shots import router as shots_router
from app.services.shot_database import initialize_shot_database

initialize_shot_database()
app.include_router(shots_router, prefix=settings.api_prefix)


# Storyboard management
from app.api.routes.storyboards import router as storyboards_router
from app.services.storyboard_database import initialize_storyboard_database

initialize_storyboard_database()
app.include_router(storyboards_router, prefix=settings.api_prefix)

from app.api.routes.videos import router as videos_router

app.include_router(videos_router, prefix=settings.api_prefix)

from app.api.routes.director import router as director_router

app.include_router(director_router, prefix=settings.api_prefix)

from app.api.routes.music import router as music_router

app.include_router(music_router, prefix=settings.api_prefix)

from app.api.routes.lipsync import router as lipsync_router

app.include_router(lipsync_router, prefix=settings.api_prefix)

from app.api.routes.portrait import router as portrait_router

app.include_router(portrait_router, prefix=settings.api_prefix)

from app.api.routes.identity import router as identity_router

app.include_router(identity_router, prefix=settings.api_prefix)

from app.api.routes.voice import router as voice_router

app.include_router(voice_router, prefix=settings.api_prefix)

from app.api.routes.quality import router as quality_router

app.include_router(quality_router, prefix=settings.api_prefix)

from app.services.video_generator import initialize_video_jobs, resume_pending_jobs

initialize_video_jobs()
resume_pending_jobs()
