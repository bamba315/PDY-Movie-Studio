from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.services import media_store
from app.services.analysis import analyze_quality
from app.services.common import require_project
from app.services.job_errors import JobError
from app.services.project_database import get_connection

router = APIRouter(prefix="/projects", tags=["Quality"])


class QualityRequest(BaseModel):
    media_id: str


@router.post("/{project_id}/quality/analyze")
def quality(project_id: str, payload: QualityRequest):
    with get_connection() as connection:
        require_project(connection, project_id)
        media = connection.execute(
            "SELECT * FROM media WHERE id = ? AND project_id = ? AND kind = 'video'",
            (payload.media_id, project_id),
        ).fetchone()
        if media is None:
            raise HTTPException(status_code=404, detail="Video media not found")
    path = media_store.absolute_path(media["path"])
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Video file is missing")
    try:
        return analyze_quality(path)
    except JobError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
