from datetime import datetime, timezone
from uuid import uuid4

from fastapi import APIRouter, HTTPException, status

from app.models.jobs import ProjectUpdate
from app.models.project import ProjectCreate
from app.services import media_store
from app.services.common import update_fields
from app.services.deletion import delete_project_records
from app.services.project_database import get_connection

router = APIRouter(prefix="/projects", tags=["Projects"])

def utc_now():
    return datetime.now(timezone.utc).isoformat()

@router.post("", status_code=status.HTTP_201_CREATED)
def create_project(payload: ProjectCreate):
    now = utc_now()
    project_id = str(uuid4())

    with get_connection() as connection:
        connection.execute(
            """
            INSERT INTO projects
            (id, title, description, genre, status, created_at, updated_at,
             visual_style, video_engine)
            VALUES (?, ?, ?, ?, 'draft', ?, ?, ?, ?)
            """,
            (
                project_id,
                payload.title.strip(),
                payload.description.strip(),
                payload.genre.strip(),
                now,
                now,
                payload.visual_style,
                payload.video_engine,
            ),
        )

    return get_project(project_id)

@router.get("")
def list_projects():
    with get_connection() as connection:
        rows = connection.execute(
            "SELECT * FROM projects ORDER BY created_at DESC"
        ).fetchall()
    return [dict(row) for row in rows]

@router.get("/{project_id}")
def get_project(project_id: str):
    with get_connection() as connection:
        row = connection.execute(
            "SELECT * FROM projects WHERE id = ?",
            (project_id,),
        ).fetchone()

    if row is None:
        raise HTTPException(status_code=404, detail="Project not found")

    return dict(row)

@router.patch("/{project_id}")
def update_project(project_id: str, payload: ProjectUpdate):
    changes = update_fields(payload)
    changes["updated_at"] = utc_now()
    assignments = ", ".join(f"{field} = ?" for field in changes)

    with get_connection() as connection:
        connection.execute(
            f"UPDATE projects SET {assignments} WHERE id = ?",
            (*changes.values(), project_id),
        )

    return get_project(project_id)

@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_project(project_id: str):
    with get_connection() as connection:
        found = delete_project_records(connection, project_id)

    if not found:
        raise HTTPException(status_code=404, detail="Project not found")

    media_store.remove_project_folder(project_id)

    return None
