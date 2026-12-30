from datetime import datetime, timezone
from uuid import uuid4

from fastapi import APIRouter, HTTPException, status

from app.models.project import ProjectCreate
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
            (id, title, description, genre, status, created_at, updated_at)
            VALUES (?, ?, ?, ?, 'draft', ?, ?)
            """,
            (
                project_id,
                payload.title.strip(),
                payload.description.strip(),
                payload.genre.strip(),
                now,
                now,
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

@router.delete("/{project_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_project(project_id: str):
    with get_connection() as connection:
        cursor = connection.execute(
            "DELETE FROM projects WHERE id = ?",
            (project_id,),
        )

    if cursor.rowcount == 0:
        raise HTTPException(status_code=404, detail="Project not found")

    return None
