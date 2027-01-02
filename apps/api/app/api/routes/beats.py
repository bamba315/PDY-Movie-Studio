from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from app.services import media_store
from app.services.analysis import analyze_beats
from app.services.common import require_project, utc_now
from app.services.job_errors import JobError
from app.services.project_database import get_connection

router = APIRouter(prefix="/projects", tags=["Beat Analysis"])


class BeatRequest(BaseModel):
    media_id: str


@router.post("/{project_id}/cues/{cue_id}/beats")
def cue_beats(project_id: str, cue_id: str, payload: BeatRequest):
    with get_connection() as connection:
        require_project(connection, project_id)
        cue = connection.execute(
            "SELECT * FROM audio_cues WHERE id = ? AND project_id = ?",
            (cue_id, project_id),
        ).fetchone()
        if cue is None:
            raise HTTPException(status_code=404, detail="Audio cue not found")
        if cue["kind"] != "music":
            raise HTTPException(status_code=422, detail="Beat analysis is for music cues")
        media = connection.execute(
            "SELECT * FROM media WHERE id = ? AND project_id = ? AND kind = 'audio' "
            "AND owner_type = 'cue' AND owner_id = ?",
            (payload.media_id, project_id, cue_id),
        ).fetchone()
        if media is None:
            raise HTTPException(status_code=404, detail="Audio media not found")
    path = media_store.absolute_path(media["path"])
    if not path.is_file():
        raise HTTPException(status_code=404, detail="Audio file is missing")
    try:
        result = analyze_beats(path)
    except JobError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc

    # The tempo describes the audio already there, so saving it must not mark
    # that audio outdated the way editing the cue's BPM does.
    tempo = round(result["bpm"])
    result["saved"] = 40 <= tempo <= 240
    if result["saved"]:
        with get_connection() as connection:
            connection.execute(
                "UPDATE audio_cues SET bpm = ?, updated_at = ? WHERE id = ?",
                (tempo, utc_now(), cue_id),
            )
    return result
