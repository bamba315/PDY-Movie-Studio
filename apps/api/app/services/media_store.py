"""Files on disk plus their database records.

Stored file names are generated here, so client input never becomes a path.
"""

import shutil
from pathlib import Path
from uuid import uuid4

from app.core.config import get_settings
from app.services.common import utc_now
from app.services.project_database import get_connection

EXTENSIONS = {
    "image": {".png", ".jpg", ".jpeg", ".webp"},
    "video": {".mp4", ".webm", ".mov", ".mkv"},
    "audio": {".wav", ".mp3", ".flac", ".ogg", ".m4a"},
    "model": {".blend"},
}

OWNER_TABLES = {
    "project": "projects",
    "character": "characters",
    "asset": "assets",
    "panel": "storyboard_panels",
    "shot": "shots",
    "cue": "audio_cues",
}


def kind_for(filename: str) -> str | None:
    suffix = Path(filename).suffix.lower()
    return next((kind for kind, exts in EXTENSIONS.items() if suffix in exts), None)


def absolute_path(relative: str) -> Path:
    return get_settings().media_root / relative


def new_relative_path(project_id: str, filename: str) -> str:
    relative = f"{project_id}/{uuid4().hex}{Path(filename).suffix.lower()}"
    absolute_path(relative).parent.mkdir(parents=True, exist_ok=True)
    return relative


def owner_belongs_to_project(connection, project_id, owner_type, owner_id) -> bool:
    queries = {
        "project": "SELECT 1 FROM projects WHERE id = ? AND id = ?",
        "character": "SELECT 1 FROM characters WHERE id = ? AND project_id = ?",
        "asset": "SELECT 1 FROM assets WHERE id = ? AND project_id = ?",
        "panel": "SELECT 1 FROM storyboard_panels WHERE id = ? AND project_id = ?",
        "cue": "SELECT 1 FROM audio_cues WHERE id = ? AND project_id = ?",
        "shot": (
            "SELECT 1 FROM shots JOIN scenes ON scenes.id = shots.scene_id "
            "WHERE shots.id = ? AND scenes.project_id = ?"
        ),
    }
    query = queries[owner_type]
    return connection.execute(query, (owner_id, project_id)).fetchone() is not None


def register(project_id, owner_type, owner_id, relative, name, job_id=None) -> dict:
    record = {
        "id": str(uuid4()),
        "project_id": project_id,
        "owner_type": owner_type,
        "owner_id": owner_id,
        "kind": kind_for(relative),
        "name": name,
        "path": relative,
        "size_bytes": absolute_path(relative).stat().st_size,
        "job_id": job_id,
        "created_at": utc_now(),
    }
    with get_connection() as connection:
        connection.execute(
            f"INSERT INTO media ({', '.join(record)}) "
            f"VALUES ({', '.join('?' * len(record))})",
            list(record.values()),
        )
    return record


def latest(connection, owner_type: str, owner_id: str, kind: str):
    return connection.execute(
        "SELECT * FROM media WHERE owner_type = ? AND owner_id = ? AND kind = ? "
        "ORDER BY created_at DESC, rowid DESC LIMIT 1",
        (owner_type, owner_id, kind),
    ).fetchone()


def remove_files(paths) -> None:
    for relative in paths:
        absolute_path(relative).unlink(missing_ok=True)


def remove_project_folder(project_id: str) -> None:
    shutil.rmtree(get_settings().media_root / project_id, ignore_errors=True)
