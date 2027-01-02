from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from app.api.routes import (
    assets, audio, beats, characters, jobs, media, music, pipeline, progress, projects,
    quality, shots, storyboards, system,
)
from app.core.config import get_settings
from app.services.character_database import initialize_character_database
from app.services.jobs import Worker
from app.services.pipeline_database import initialize_pipeline_database
from app.services.project_database import initialize_database
from app.services.shot_database import initialize_shot_database
from app.services.storyboard_database import initialize_storyboard_database
from app.services.studio_database import initialize_studio_database

settings = get_settings()

# Order matters: each table comes after the tables it references.
for initialize in (
    initialize_database,
    initialize_pipeline_database,
    initialize_character_database,
    initialize_shot_database,
    initialize_storyboard_database,
    initialize_studio_database,
):
    initialize()


@asynccontextmanager
async def lifespan(app: FastAPI):
    worker = Worker() if settings.worker_enabled else None
    if worker:
        worker.start()
    yield
    if worker:
        worker.stop()


app = FastAPI(
    title=settings.app_name,
    version=settings.app_version,
    description="Backend API for PDY Movie Studio.",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
)

for module in (
    system, projects, pipeline, characters, shots, storyboards, assets, media,
    jobs, progress, audio, beats, quality, music,
):
    app.include_router(module.router, prefix=settings.api_prefix)


if settings.static_dir:
    # Desktop app: this server also serves the web interface.
    app.mount("/", StaticFiles(directory=settings.static_dir, html=True), name="web")
else:

    @app.get("/")
    async def root():
        return {
            "application": settings.app_name,
            "version": settings.app_version,
            "message": "PDY Movie Studio API is running.",
            "documentation": "/docs",
        }
