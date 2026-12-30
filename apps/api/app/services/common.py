"""Small helpers shared by the route modules."""

from datetime import datetime, timezone

from fastapi import HTTPException


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def require_project(connection, project_id: str):
    row = connection.execute(
        "SELECT * FROM projects WHERE id = ?", (project_id,)
    ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Project not found")
    return row


def update_fields(payload, nullable: tuple[str, ...] = ()) -> dict:
    """Fields the client sent, rejecting null where the column requires a value."""
    changes = payload.model_dump(exclude_unset=True)
    if not changes:
        raise HTTPException(status_code=400, detail="No update fields supplied")
    nulls = [k for k, v in changes.items() if v is None and k not in nullable]
    if nulls:
        raise HTTPException(status_code=422, detail=f"{', '.join(nulls)} cannot be null")
    return changes
