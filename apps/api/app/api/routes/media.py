import mimetypes
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, HTTPException, Query, Request, status
from fastapi.responses import FileResponse

from app.core.config import get_settings
from app.services import media_store
from app.services.common import require_project
from app.services.project_database import get_connection

router = APIRouter(prefix="/projects", tags=["Media"])

OwnerType = Literal["project", "character", "asset", "panel", "shot", "cue"]


def require_media(connection, project_id: str, media_id: str):
    row = connection.execute(
        "SELECT * FROM media WHERE id = ? AND project_id = ?", (media_id, project_id)
    ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Media not found")
    return row


@router.get("/{project_id}/media")
def list_media(project_id: str, owner_type: OwnerType | None = None, owner_id: str | None = None):
    with get_connection() as connection:
        require_project(connection, project_id)
        rows = connection.execute(
            "SELECT * FROM media WHERE project_id = ? "
            "AND owner_type = COALESCE(?, owner_type) AND owner_id = COALESCE(?, owner_id) "
            "ORDER BY created_at DESC, rowid DESC",
            (project_id, owner_type, owner_id),
        ).fetchall()
    return [dict(row) for row in rows]


@router.post("/{project_id}/media", status_code=status.HTTP_201_CREATED)
async def upload_media(
    project_id: str,
    request: Request,
    owner_type: OwnerType,
    owner_id: str,
    filename: str = Query(min_length=1, max_length=255),
):
    """The request body is the file itself."""
    # This content type forces a CORS preflight, so other websites cannot upload.
    if request.headers.get("content-type") != "application/octet-stream":
        raise HTTPException(status_code=415, detail="Send the file as application/octet-stream")
    if media_store.kind_for(filename) is None:
        raise HTTPException(status_code=422, detail="Unsupported file type")

    with get_connection() as connection:
        require_project(connection, project_id)
        if not media_store.owner_belongs_to_project(connection, project_id, owner_type, owner_id):
            raise HTTPException(status_code=404, detail="Owner not found in this project")

    relative = media_store.new_relative_path(project_id, filename)
    destination = media_store.absolute_path(relative)
    limit = get_settings().max_upload_mb * 1024 * 1024
    size, complete = 0, False
    try:
        with destination.open("wb") as handle:
            async for chunk in request.stream():
                size += len(chunk)
                if size > limit:
                    raise HTTPException(status_code=413, detail="File is too large")
                handle.write(chunk)
        if size == 0:
            raise HTTPException(status_code=422, detail="File is empty")
        complete = True
    finally:
        if not complete:
            destination.unlink(missing_ok=True)

    return media_store.register(
        project_id, owner_type, owner_id, relative, Path(filename).name
    )


@router.get("/{project_id}/media/{media_id}/file")
def get_media_file(project_id: str, media_id: str):
    with get_connection() as connection:
        row = require_media(connection, project_id, media_id)
    path = media_store.absolute_path(row["path"])
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Media file is missing from storage")
    return FileResponse(
        path,
        media_type=mimetypes.guess_type(path.name)[0] or "application/octet-stream",
        headers={"X-Content-Type-Options": "nosniff"},
    )


@router.delete("/{project_id}/media/{media_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_media(project_id: str, media_id: str):
    with get_connection() as connection:
        row = require_media(connection, project_id, media_id)
        connection.execute("DELETE FROM media WHERE id = ?", (media_id,))
    media_store.remove_files([row["path"]])
