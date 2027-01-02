from fastapi import APIRouter, HTTPException, status

from app.core.config import get_settings
from app.models.jobs import BatchCreate, JobCreate
from app.services import jobs, media_store
from app.services.common import require_project
from app.services.project_database import get_connection

router = APIRouter(prefix="/projects", tags=["Generation Jobs"])

OWNER_OF = {
    "character_reference": ("character", "image"),
    "asset_reference": ("asset", "image"),
    "storyboard_image": ("panel", "image"),
    "shot_video": ("shot", "video"),
    "blender_render": ("shot", "video"),
    "assemble_film": ("project", "video"),
    "cue_audio": ("cue", "audio"),
    "video_upscale": ("shot", "video"),
    "story": ("project", "video"),
    "lip_sync": ("shot", "video"),
    "face_swap": ("shot", "video"),
    "expression": ("shot", "video"),
    "clone_voice": ("cue", "audio"),
}

CANDIDATES = {
    "character_reference": "SELECT id FROM characters WHERE project_id = ? ORDER BY name",
    "asset_reference": "SELECT id FROM assets WHERE project_id = ? ORDER BY kind, name",
    "storyboard_image": (
        "SELECT id FROM storyboard_panels WHERE project_id = ? ORDER BY shot_id, panel_number"
    ),
    "shot_video": (
        "SELECT shots.id FROM shots JOIN scenes ON scenes.id = shots.scene_id "
        "WHERE scenes.project_id = ? ORDER BY scenes.scene_number, shots.shot_number"
    ),
    "cue_audio": "SELECT id FROM audio_cues WHERE project_id = ? ORDER BY created_at",
    "video_upscale": (
        "SELECT shots.id FROM shots JOIN scenes ON scenes.id = shots.scene_id "
        "WHERE scenes.project_id = ? ORDER BY scenes.scene_number, shots.shot_number"
    ),
}


def too_long(connection, shot_id: str) -> str | None:
    limit = get_settings().video_max_seconds
    row = connection.execute(
        "SELECT duration_seconds FROM shots WHERE id = ?", (shot_id,)
    ).fetchone()
    if row["duration_seconds"] and row["duration_seconds"] > limit:
        return (
            f"Shot is {row['duration_seconds']}s but a generated clip is at most {limit}s. "
            "Shorten or split the shot."
        )
    return None


def require_job(connection, project_id: str, job_id: str):
    row = connection.execute(
        "SELECT * FROM jobs WHERE id = ? AND project_id = ?", (job_id, project_id)
    ).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Job not found")
    return row


@router.get("/{project_id}/jobs")
def list_jobs(project_id: str):
    with get_connection() as connection:
        require_project(connection, project_id)
        rows = connection.execute(
            "SELECT * FROM jobs WHERE project_id = ? ORDER BY created_at DESC, rowid DESC",
            (project_id,),
        ).fetchall()
    return [jobs.to_dict(row) for row in rows]


@router.get("/{project_id}/jobs/{job_id}")
def get_job(project_id: str, job_id: str):
    with get_connection() as connection:
        return jobs.to_dict(require_job(connection, project_id, job_id))


@router.post("/{project_id}/jobs", status_code=status.HTTP_201_CREATED)
def create_job(project_id: str, payload: JobCreate):
    params = payload.params.model_dump(exclude_none=True)
    owner_type, _ = OWNER_OF[payload.type]
    with get_connection() as connection:
        require_project(connection, project_id)
        if not media_store.owner_belongs_to_project(
            connection, project_id, owner_type, payload.target_id
        ):
            raise HTTPException(status_code=404, detail="Target not found in this project")
        if payload.type == "shot_video" and (problem := too_long(connection, payload.target_id)):
            raise HTTPException(status_code=422, detail=problem)
        if payload.type == "video_upscale" and not media_store.latest(
            connection, "shot", payload.target_id, "video"
        ):
            raise HTTPException(status_code=422, detail="This shot has no video to sharpen")
        if payload.type == "story":
            if not params.get("prompt"):
                raise HTTPException(status_code=422, detail="Describe the film you want")
            if connection.execute(
                "SELECT 1 FROM scenes WHERE project_id = ?", (project_id,)
            ).fetchone():
                raise HTTPException(
                    status_code=409, detail="This production already has scenes. Start a new one."
                )
        if payload.type == "blender_render":
            source = connection.execute(
                "SELECT 1 FROM media WHERE id = ? AND project_id = ? AND kind = 'model'",
                (params.get("source_media_id"), project_id),
            ).fetchone()
            if source is None:
                raise HTTPException(status_code=422, detail="Choose an uploaded .blend file")
            if params.get("frame_end", 10**7) < params.get("frame_start", 0):
                raise HTTPException(status_code=422, detail="frame_end is before frame_start")
        job = jobs.enqueue(connection, project_id, payload.type, payload.target_id, params)
    if job is None:
        raise HTTPException(status_code=409, detail="This job is already queued or running")
    return job


@router.post("/{project_id}/jobs/batch", status_code=status.HTTP_201_CREATED)
def create_batch(project_id: str, payload: BatchCreate):
    params = payload.params.model_dump(exclude_none=True)
    owner_type, kind = OWNER_OF[payload.type]
    created, skipped = [], []
    with get_connection() as connection:
        require_project(connection, project_id)
        for row in connection.execute(CANDIDATES[payload.type], (project_id,)).fetchall():
            outdated = payload.type == "cue_audio" and connection.execute(
                "SELECT 1 FROM audio_cues WHERE id = ? AND status = 'outdated'", (row["id"],)
            ).fetchone()
            existing = media_store.latest(connection, owner_type, row["id"], kind)
            if payload.type == "video_upscale":
                # Only videos that have not been sharpened yet.
                if existing is None or existing["name"].startswith("sharp"):
                    continue
            elif existing and not outdated:
                continue
            if payload.type == "shot_video" and (problem := too_long(connection, row["id"])):
                skipped.append({"target_id": row["id"], "reason": problem})
                continue
            job = jobs.enqueue(connection, project_id, payload.type, row["id"], dict(params))
            if job:
                created.append(job)
    return {"created": created, "skipped": skipped}


@router.post("/{project_id}/jobs/{job_id}/cancel")
def cancel_job(project_id: str, job_id: str):
    with get_connection() as connection:
        connection.execute("BEGIN IMMEDIATE")
        if require_job(connection, project_id, job_id)["status"] not in jobs.ACTIVE:
            raise HTTPException(status_code=409, detail="Job has already finished")
        jobs.set_status(connection, job_id, "cancelled")
        return jobs.to_dict(require_job(connection, project_id, job_id))


@router.post("/{project_id}/jobs/{job_id}/retry", status_code=status.HTTP_201_CREATED)
def retry_job(project_id: str, job_id: str):
    with get_connection() as connection:
        connection.execute("BEGIN IMMEDIATE")
        old = jobs.to_dict(require_job(connection, project_id, job_id))
        if old["status"] not in ("failed", "cancelled"):
            raise HTTPException(status_code=409, detail="Only failed or cancelled jobs can be retried")
        job = jobs.enqueue(connection, project_id, old["type"], old["target_id"], old["params"])
    if job is None:
        raise HTTPException(status_code=409, detail="This job is already queued or running")
    return job


@router.delete("/{project_id}/jobs/{job_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_job(project_id: str, job_id: str):
    with get_connection() as connection:
        connection.execute("BEGIN IMMEDIATE")
        if require_job(connection, project_id, job_id)["status"] not in ("failed", "cancelled"):
            raise HTTPException(status_code=409, detail="Only failed or cancelled jobs can be deleted")
        connection.execute("DELETE FROM jobs WHERE id = ?", (job_id,))


@router.delete("/{project_id}/jobs")
def clear_failed_jobs(project_id: str):
    with get_connection() as connection:
        require_project(connection, project_id)
        deleted = connection.execute(
            "DELETE FROM jobs WHERE project_id = ? AND status IN ('failed', 'cancelled')",
            (project_id,),
        ).rowcount
    return {"deleted": deleted}
