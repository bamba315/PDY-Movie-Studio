import sqlite3
from uuid import uuid4

from fastapi import APIRouter, HTTPException, status

from app.models.assets import AssetCreate, AssetKind, AssetUpdate
from app.services import media_store
from app.services.common import require_project, update_fields, utc_now
from app.services.deletion import prune_orphans
from app.services.project_database import get_connection

router = APIRouter(prefix="/projects", tags=["Production Assets"])

DUPLICATE = "An asset of this kind with this name already exists"


def require_asset(connection, project_id: str, asset_id: str):
    row = connection.execute(
        "SELECT * FROM assets WHERE id = ? AND project_id = ?", (asset_id, project_id)
    ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Asset not found")
    return row


@router.get("/{project_id}/assets")
def list_assets(project_id: str, kind: AssetKind | None = None):
    with get_connection() as connection:
        require_project(connection, project_id)
        rows = connection.execute(
            "SELECT * FROM assets WHERE project_id = ? AND kind = COALESCE(?, kind) "
            "ORDER BY kind, name",
            (project_id, kind),
        ).fetchall()
    return [dict(row) for row in rows]


@router.post("/{project_id}/assets", status_code=status.HTTP_201_CREATED)
def create_asset(project_id: str, payload: AssetCreate):
    asset_id, now = str(uuid4()), utc_now()
    with get_connection() as connection:
        require_project(connection, project_id)
        try:
            connection.execute(
                "INSERT INTO assets (id, project_id, kind, name, description, "
                "visual_prompt, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (asset_id, project_id, payload.kind, payload.name, payload.description,
                 payload.visual_prompt, now, now),
            )
        except sqlite3.IntegrityError as exc:
            raise HTTPException(status_code=409, detail=DUPLICATE) from exc
        return dict(require_asset(connection, project_id, asset_id))


@router.patch("/{project_id}/assets/{asset_id}")
def update_asset(project_id: str, asset_id: str, payload: AssetUpdate):
    changes = update_fields(payload)
    changes["updated_at"] = utc_now()
    assignments = ", ".join(f"{field} = ?" for field in changes)
    with get_connection() as connection:
        require_asset(connection, project_id, asset_id)
        try:
            connection.execute(
                f"UPDATE assets SET {assignments} WHERE id = ?", (*changes.values(), asset_id)
            )
        except sqlite3.IntegrityError as exc:
            raise HTTPException(status_code=409, detail=DUPLICATE) from exc
        return dict(require_asset(connection, project_id, asset_id))


@router.delete("/{project_id}/assets/{asset_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_asset(project_id: str, asset_id: str):
    with get_connection() as connection:
        require_asset(connection, project_id, asset_id)
        connection.execute("DELETE FROM assets WHERE id = ?", (asset_id,))
        paths = prune_orphans(connection)
    media_store.remove_files(paths)
