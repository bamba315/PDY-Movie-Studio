from datetime import datetime, timezone
from uuid import uuid4

from fastapi import APIRouter, HTTPException, status

from app.models.pipeline import ScreenplayUpdate, SceneCreate, SceneUpdate
from app.services import media_store
from app.services.common import update_fields
from app.services.deletion import delete_scene_records, prune_orphans
from app.services.project_database import get_connection

router = APIRouter(prefix="/projects", tags=["Production Pipeline"])

def now():
    return datetime.now(timezone.utc).isoformat()

def require_project(connection, project_id):
    project = connection.execute(
        "SELECT id FROM projects WHERE id = ?", (project_id,)
    ).fetchone()

    if project is None:
        raise HTTPException(status_code=404, detail="Project not found")

@router.get("/{project_id}/screenplay")
def get_screenplay(project_id: str):
    with get_connection() as connection:
        require_project(connection, project_id)

        row = connection.execute(
            "SELECT * FROM screenplays WHERE project_id = ?",
            (project_id,),
        ).fetchone()

    if row is None:
        return {
            "id": None,
            "project_id": project_id,
            "content": "",
            "updated_at": None,
        }

    return dict(row)

@router.put("/{project_id}/screenplay")
def save_screenplay(project_id: str, payload: ScreenplayUpdate):
    updated = now()

    with get_connection() as connection:
        require_project(connection, project_id)

        existing = connection.execute(
            "SELECT id FROM screenplays WHERE project_id = ?",
            (project_id,),
        ).fetchone()

        if existing:
            connection.execute(
                "UPDATE screenplays SET content = ?, updated_at = ? WHERE project_id = ?",
                (payload.content, updated, project_id),
            )
        else:
            connection.execute(
                """
                INSERT INTO screenplays (id, project_id, content, updated_at)
                VALUES (?, ?, ?, ?)
                """,
                (str(uuid4()), project_id, payload.content, updated),
            )

        row = connection.execute(
            "SELECT * FROM screenplays WHERE project_id = ?",
            (project_id,),
        ).fetchone()

    return dict(row)

@router.get("/{project_id}/scenes")
def list_scenes(project_id: str):
    with get_connection() as connection:
        require_project(connection, project_id)

        rows = connection.execute(
            "SELECT * FROM scenes WHERE project_id = ? ORDER BY scene_number",
            (project_id,),
        ).fetchall()

    return [dict(row) for row in rows]

@router.post("/{project_id}/scenes", status_code=status.HTTP_201_CREATED)
def create_scene(project_id: str, payload: SceneCreate):
    scene_id = str(uuid4())
    timestamp = now()

    with get_connection() as connection:
        require_project(connection, project_id)

        try:
            connection.execute(
                """
                INSERT INTO scenes (
                    id, project_id, scene_number, title, location,
                    summary, duration_seconds, created_at, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    scene_id, project_id, payload.scene_number,
                    payload.title.strip(), payload.location.strip(),
                    payload.summary.strip(), payload.duration_seconds,
                    timestamp, timestamp,
                ),
            )
        except Exception as exc:
            if "UNIQUE constraint failed" in str(exc):
                raise HTTPException(
                    status_code=409,
                    detail="A scene with this number already exists in this project",
                )
            raise

        row = connection.execute(
            "SELECT * FROM scenes WHERE id = ?", (scene_id,)
        ).fetchone()

    return dict(row)

@router.patch("/{project_id}/scenes/{scene_id}")
def update_scene(project_id: str, scene_id: str, payload: SceneUpdate):
    changes = update_fields(payload, nullable=("duration_seconds",))

    allowed = {
        "scene_number", "title", "location",
        "summary", "duration_seconds",
    }

    if any(key not in allowed for key in changes):
        raise HTTPException(status_code=400, detail="Invalid field")

    if "title" in changes and changes["title"] is not None:
        changes["title"] = changes["title"].strip()

    if "location" in changes and changes["location"] is not None:
        changes["location"] = changes["location"].strip()

    if "summary" in changes and changes["summary"] is not None:
        changes["summary"] = changes["summary"].strip()

    changes["updated_at"] = now()

    with get_connection() as connection:
        require_project(connection, project_id)

        existing = connection.execute(
            "SELECT id FROM scenes WHERE id = ? AND project_id = ?",
            (scene_id, project_id),
        ).fetchone()

        if existing is None:
            raise HTTPException(status_code=404, detail="Scene not found")

        columns = ", ".join(f"{key} = ?" for key in changes)

        try:
            connection.execute(
                f"UPDATE scenes SET {columns} WHERE id = ? AND project_id = ?",
                (*changes.values(), scene_id, project_id),
            )
        except Exception as exc:
            if "UNIQUE constraint failed" in str(exc):
                raise HTTPException(
                    status_code=409,
                    detail="A scene with this number already exists",
                )
            raise

        row = connection.execute(
            "SELECT * FROM scenes WHERE id = ?", (scene_id,)
        ).fetchone()

    return dict(row)

@router.delete("/{project_id}/scenes/{scene_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_scene(project_id: str, scene_id: str):
    with get_connection() as connection:
        require_project(connection, project_id)

        if not delete_scene_records(connection, project_id, scene_id):
            raise HTTPException(status_code=404, detail="Scene not found")
        paths = prune_orphans(connection)

    media_store.remove_files(paths)
    return None
