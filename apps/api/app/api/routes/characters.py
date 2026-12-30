from datetime import datetime, timezone
from uuid import uuid4

from fastapi import APIRouter, HTTPException, status

from app.models.characters import CharacterCreate, CharacterUpdate
from app.services import media_store
from app.services.common import update_fields
from app.services.deletion import prune_orphans
from app.services.project_database import get_connection

router = APIRouter(tags=["Character Bible"])


def utc_now():
    return datetime.now(timezone.utc).isoformat()


def verify_project(connection, project_id):
    project = connection.execute(
        "SELECT id FROM projects WHERE id = ?", (project_id,)
    ).fetchone()
    if project is None:
        raise HTTPException(status_code=404, detail="Project not found")


@router.get("/projects/{project_id}/characters")
def list_characters(project_id: str):
    with get_connection() as connection:
        verify_project(connection, project_id)
        rows = connection.execute(
            "SELECT * FROM characters WHERE project_id = ? ORDER BY name",
            (project_id,),
        ).fetchall()
        return [dict(row) for row in rows]


@router.post("/projects/{project_id}/characters", status_code=status.HTTP_201_CREATED)
def create_character(project_id: str, payload: CharacterCreate):
    now = utc_now()
    character_id = str(uuid4())

    with get_connection() as connection:
        verify_project(connection, project_id)

        try:
            connection.execute(
                """
                INSERT INTO characters (
                    id, project_id, name, role, description,
                    visual_prompt, voice_description, voice, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    character_id, project_id, payload.name, payload.role,
                    payload.description, payload.visual_prompt,
                    payload.voice_description, payload.voice, now, now,
                ),
            )
        except Exception as exc:
            if "UNIQUE constraint failed" in str(exc):
                raise HTTPException(
                    status_code=409,
                    detail="A character with this name already exists in the project",
                )
            raise

        row = connection.execute(
            "SELECT * FROM characters WHERE id = ?", (character_id,)
        ).fetchone()
        return dict(row)


@router.patch("/projects/{project_id}/characters/{character_id}")
def update_character(project_id: str, character_id: str, payload: CharacterUpdate):
    changes = update_fields(payload)

    allowed = {"name", "role", "description", "visual_prompt", "voice_description", "voice"}
    if not set(changes).issubset(allowed):
        raise HTTPException(status_code=400, detail="Invalid update fields")

    changes["updated_at"] = utc_now()
    assignments = ", ".join(f"{key} = ?" for key in changes)
    values = list(changes.values()) + [character_id, project_id]

    with get_connection() as connection:
        verify_project(connection, project_id)
        try:
            cursor = connection.execute(
                f"UPDATE characters SET {assignments} WHERE id = ? AND project_id = ?",
                values,
            )
        except Exception as exc:
            if "UNIQUE constraint failed" in str(exc):
                raise HTTPException(status_code=409, detail="Character name already exists")
            raise

        if cursor.rowcount == 0:
            raise HTTPException(status_code=404, detail="Character not found")

        row = connection.execute(
            "SELECT * FROM characters WHERE id = ?", (character_id,)
        ).fetchone()
        return dict(row)


@router.delete("/projects/{project_id}/characters/{character_id}")
def delete_character(project_id: str, character_id: str):
    with get_connection() as connection:
        verify_project(connection, project_id)
        cursor = connection.execute(
            "DELETE FROM characters WHERE id = ? AND project_id = ?",
            (character_id, project_id),
        )
        if cursor.rowcount == 0:
            raise HTTPException(status_code=404, detail="Character not found")
        paths = prune_orphans(connection)

    media_store.remove_files(paths)
    return {"message": "Character deleted", "character_id": character_id}
