import sqlite3
import uuid
from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException, status

from app.models.storyboard import StoryboardCreate, StoryboardUpdate
from app.services import media_store
from app.services.common import update_fields
from app.services.deletion import prune_orphans
from app.services.project_database import get_connection


router = APIRouter(prefix="/projects", tags=["Storyboards"])


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


@router.get("/{project_id}/storyboards")
def list_storyboards(project_id: str):
    with get_connection() as connection:
        project = connection.execute(
            "SELECT id FROM projects WHERE id = ?", (project_id,)
        ).fetchone()

        if project is None:
            raise HTTPException(status_code=404, detail="Project not found")

        rows = connection.execute(
            """
            SELECT * FROM storyboard_panels
            WHERE project_id = ?
            ORDER BY shot_id, panel_number
            """,
            (project_id,),
        ).fetchall()

        return [dict(row) for row in rows]


@router.post("/{project_id}/storyboards", status_code=status.HTTP_201_CREATED)
def create_storyboard(project_id: str, payload: StoryboardCreate):
    now = utc_now()
    panel_id = str(uuid.uuid4())

    with get_connection() as connection:
        project = connection.execute(
            "SELECT id FROM projects WHERE id = ?", (project_id,)
        ).fetchone()

        if project is None:
            raise HTTPException(status_code=404, detail="Project not found")

        shot = connection.execute(
            """
            SELECT shots.id
            FROM shots
            JOIN scenes ON scenes.id = shots.scene_id
            WHERE shots.id = ? AND scenes.project_id = ?
            """,
            (payload.shot_id, project_id),
        ).fetchone()

        if shot is None:
            raise HTTPException(
                status_code=404,
                detail="Shot not found in this project",
            )

        try:
            connection.execute(
                """
                INSERT INTO storyboard_panels (
                    id, project_id, shot_id, panel_number, title,
                    description, visual_prompt, camera_framing,
                    image_path, status, created_at, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 'planned', ?, ?)
                """,
                (
                    panel_id, project_id, payload.shot_id,
                    payload.panel_number, payload.title,
                    payload.description, payload.visual_prompt,
                    payload.camera_framing, payload.image_path,
                    now, now,
                ),
            )
        except sqlite3.IntegrityError as exc:
            raise HTTPException(
                status_code=409,
                detail="Panel number already exists for this shot",
            ) from exc

        row = connection.execute(
            "SELECT * FROM storyboard_panels WHERE id = ?",
            (panel_id,),
        ).fetchone()

        return dict(row)


@router.patch("/{project_id}/storyboards/{panel_id}")
def update_storyboard(
    project_id: str,
    panel_id: str,
    payload: StoryboardUpdate,
):
    changes = update_fields(payload, nullable=("image_path",))

    changes["updated_at"] = utc_now()

    with get_connection() as connection:
        panel = connection.execute(
            """
            SELECT id FROM storyboard_panels
            WHERE id = ? AND project_id = ?
            """,
            (panel_id, project_id),
        ).fetchone()

        if panel is None:
            raise HTTPException(status_code=404, detail="Storyboard panel not found")

        assignments = ", ".join(f"{field} = ?" for field in changes)

        try:
            connection.execute(
                f"""
                UPDATE storyboard_panels
                SET {assignments}
                WHERE id = ? AND project_id = ?
                """,
                list(changes.values()) + [panel_id, project_id],
            )
        except sqlite3.IntegrityError as exc:
            raise HTTPException(
                status_code=409,
                detail="Panel number already exists for this shot",
            ) from exc

        updated = connection.execute(
            "SELECT * FROM storyboard_panels WHERE id = ?",
            (panel_id,),
        ).fetchone()

        return dict(updated)


@router.delete("/{project_id}/storyboards/{panel_id}")
def delete_storyboard(project_id: str, panel_id: str):
    with get_connection() as connection:
        cursor = connection.execute(
            """
            DELETE FROM storyboard_panels
            WHERE id = ? AND project_id = ?
            """,
            (panel_id, project_id),
        )

        if cursor.rowcount == 0:
            raise HTTPException(
                status_code=404,
                detail="Storyboard panel not found",
            )
        paths = prune_orphans(connection)

    media_store.remove_files(paths)
    return {"message": "Storyboard panel deleted", "panel_id": panel_id}
