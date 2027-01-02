import sqlite3
from datetime import datetime, timezone
from uuid import uuid4

from fastapi import APIRouter, HTTPException, status

from app.models.shots import ShotCreate, ShotReorder, ShotUpdate
from app.services import media_store
from app.services.common import require_project, update_fields
from app.services.deletion import delete_shot_records, prune_orphans
from app.services.project_database import get_connection


router = APIRouter(tags=["Shot Planning"])


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def verify_scene(connection, project_id: str, scene_id: str):
    scene = connection.execute(
        """
        SELECT id FROM scenes
        WHERE id = ? AND project_id = ?
        """,
        (scene_id, project_id),
    ).fetchone()

    if scene is None:
        raise HTTPException(status_code=404, detail="Scene not found in this project")


@router.get("/projects/{project_id}/shots")
def list_project_shots(project_id: str):
    """Every shot in film order, so a long film needs one request."""
    with get_connection() as connection:
        require_project(connection, project_id)
        rows = connection.execute(
            "SELECT shots.* FROM shots JOIN scenes ON scenes.id = shots.scene_id "
            "WHERE scenes.project_id = ? ORDER BY scenes.scene_number, shots.shot_number",
            (project_id,),
        ).fetchall()
        return [dict(row) for row in rows]


@router.get("/projects/{project_id}/scenes/{scene_id}/shots")
def list_shots(project_id: str, scene_id: str):
    with get_connection() as connection:
        verify_scene(connection, project_id, scene_id)

        rows = connection.execute(
            """
            SELECT * FROM shots
            WHERE scene_id = ?
            ORDER BY shot_number
            """,
            (scene_id,),
        ).fetchall()

        return [dict(row) for row in rows]


@router.post(
    "/projects/{project_id}/scenes/{scene_id}/shots",
    status_code=status.HTTP_201_CREATED,
)
def create_shot(project_id: str, scene_id: str, payload: ShotCreate):
    shot_id = str(uuid4())
    now = utc_now()

    with get_connection() as connection:
        verify_scene(connection, project_id, scene_id)

        try:
            connection.execute(
                """
                INSERT INTO shots (
                    id, scene_id, shot_number, title, description,
                    camera_angle, visual_prompt, duration_seconds,
                    status, created_at, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'planned', ?, ?)
                """,
                (
                    shot_id,
                    scene_id,
                    payload.shot_number,
                    payload.title.strip(),
                    payload.description.strip(),
                    payload.camera_angle.strip(),
                    payload.visual_prompt.strip(),
                    payload.duration_seconds,
                    now,
                    now,
                ),
            )
        except sqlite3.IntegrityError as exc:
            if "UNIQUE constraint failed" in str(exc):
                raise HTTPException(
                    status_code=409,
                    detail="A shot with this number already exists in this scene",
                ) from exc
            raise

        row = connection.execute(
            "SELECT * FROM shots WHERE id = ?",
            (shot_id,),
        ).fetchone()

        return dict(row)


@router.post("/projects/{project_id}/scenes/{scene_id}/shots/reorder")
def reorder_shots(project_id: str, scene_id: str, payload: ShotReorder):
    """Play a scene's shots in the given order, keeping the set of shot numbers."""
    with get_connection() as connection:
        verify_scene(connection, project_id, scene_id)
        # Lock before reading, so a shot added meanwhile cannot be left out.
        connection.execute("BEGIN IMMEDIATE")
        rows = connection.execute(
            "SELECT id, shot_number FROM shots WHERE scene_id = ? ORDER BY shot_number",
            (scene_id,),
        ).fetchall()
        if sorted(payload.shot_ids) != sorted(row["id"] for row in rows):
            raise HTTPException(
                status_code=409,
                detail="The order must list every shot of this scene exactly once",
            )

        now = utc_now()
        # Numbers are unique within a scene, so move them all out of the way first.
        connection.execute(
            "UPDATE shots SET shot_number = -shot_number WHERE scene_id = ?", (scene_id,)
        )
        connection.executemany(
            "UPDATE shots SET shot_number = ?, updated_at = ? WHERE id = ?",
            [(row["shot_number"], now, shot_id) for row, shot_id in zip(rows, payload.shot_ids)],
        )
        ordered = connection.execute(
            "SELECT * FROM shots WHERE scene_id = ? ORDER BY shot_number", (scene_id,)
        ).fetchall()
        return [dict(row) for row in ordered]


@router.patch(
    "/projects/{project_id}/scenes/{scene_id}/shots/{shot_id}"
)
def update_shot(
    project_id: str,
    scene_id: str,
    shot_id: str,
    payload: ShotUpdate,
):
    changes = update_fields(payload, nullable=("duration_seconds",))

    if "title" in changes and changes["title"] is not None:
        changes["title"] = changes["title"].strip()

    if "description" in changes and changes["description"] is not None:
        changes["description"] = changes["description"].strip()

    if "camera_angle" in changes and changes["camera_angle"] is not None:
        changes["camera_angle"] = changes["camera_angle"].strip()

    if "visual_prompt" in changes and changes["visual_prompt"] is not None:
        changes["visual_prompt"] = changes["visual_prompt"].strip()

    changes["updated_at"] = utc_now()

    with get_connection() as connection:
        verify_scene(connection, project_id, scene_id)

        existing = connection.execute(
            """
            SELECT id FROM shots
            WHERE id = ? AND scene_id = ?
            """,
            (shot_id, scene_id),
        ).fetchone()

        if existing is None:
            raise HTTPException(status_code=404, detail="Shot not found")

        assignments = ", ".join(
            f"{field} = ?" for field in changes
        )

        try:
            connection.execute(
                f"""
                UPDATE shots
                SET {assignments}
                WHERE id = ? AND scene_id = ?
                """,
                (*changes.values(), shot_id, scene_id),
            )
        except sqlite3.IntegrityError as exc:
            if "UNIQUE constraint failed" in str(exc):
                raise HTTPException(
                    status_code=409,
                    detail="A shot with this number already exists in this scene",
                ) from exc
            raise

        row = connection.execute(
            "SELECT * FROM shots WHERE id = ?",
            (shot_id,),
        ).fetchone()

        return dict(row)


@router.delete(
    "/projects/{project_id}/scenes/{scene_id}/shots/{shot_id}"
)
def delete_shot(project_id: str, scene_id: str, shot_id: str):
    with get_connection() as connection:
        verify_scene(connection, project_id, scene_id)

        if not delete_shot_records(connection, scene_id, shot_id):
            raise HTTPException(status_code=404, detail="Shot not found")
        paths = prune_orphans(connection)

    media_store.remove_files(paths)

    return {"message": "Shot deleted", "shot_id": shot_id}
