"""Persistent job queue. All state lives in the jobs table."""

import json
import logging
import threading
from uuid import uuid4

from app.core.config import get_settings
from app.services.assembly import assemble_film
from app.services.audio import generate_cue_audio
from app.services.common import utc_now
from app.services.generation import (
    generate_image, generate_video, render_blender, upscale_video,
)
from app.services.job_errors import JobCancelled, JobError, RetryableJobError
from app.services.project_database import get_connection
from app.services.performance import animate_expression, clone_voice, lip_sync, swap_face
from app.services.story import write_story

logger = logging.getLogger(__name__)

HANDLERS = {
    "character_reference": generate_image,
    "asset_reference": generate_image,
    "storyboard_image": generate_image,
    "shot_video": generate_video,
    "blender_render": render_blender,
    "assemble_film": assemble_film,
    "cue_audio": generate_cue_audio,
    "video_upscale": upscale_video,
    "story": write_story,
    "lip_sync": lip_sync,
    "face_swap": swap_face,
    "expression": animate_expression,
    "clone_voice": clone_voice,
}

ACTIVE = ("queued", "running")

# How a job's state shows on the record it generates for.
TARGET_STATUS = {
    "storyboard_image": ("storyboard_panels", {
        "queued": "generating", "running": "generating", "succeeded": "ready",
        "failed": "failed", "cancelled": "planned",
    }),
    "shot_video": ("shots", {
        "queued": "queued", "running": "generating", "succeeded": "completed",
        "failed": "failed", "cancelled": "planned",
    }),
}
TARGET_STATUS["cue_audio"] = ("audio_cues", {
    "queued": "queued", "running": "generating", "succeeded": "ready",
    "failed": "failed", "cancelled": "planned",
})
TARGET_STATUS["blender_render"] = TARGET_STATUS["shot_video"]
TARGET_STATUS["clone_voice"] = TARGET_STATUS["cue_audio"]


def to_dict(row) -> dict:
    job = dict(row)
    job["params"] = json.loads(job["params"])
    return job


def sync_target(connection, job_type: str, target_id: str, status: str) -> None:
    if job_type in TARGET_STATUS:
        table, mapping = TARGET_STATUS[job_type]
        connection.execute(
            f"UPDATE {table} SET status = ?, updated_at = ? WHERE id = ?",
            (mapping[status], utc_now(), target_id),
        )


def set_status(connection, job_id: str, status: str, error: str | None = None) -> None:
    finished = None if status in ACTIVE else utc_now()
    connection.execute(
        "UPDATE jobs SET status = ?, error = ?, finished_at = ? WHERE id = ?",
        (status, error, finished, job_id),
    )
    row = connection.execute("SELECT type, target_id FROM jobs WHERE id = ?", (job_id,)).fetchone()
    sync_target(connection, row["type"], row["target_id"], status)


def enqueue(connection, project_id: str, job_type: str, target_id: str, params: dict) -> dict | None:
    """Add a job, or return None if one is already active for the target."""
    if not connection.in_transaction:
        connection.execute("BEGIN IMMEDIATE")
    duplicate = connection.execute(
        "SELECT 1 FROM jobs WHERE type = ? AND target_id = ? AND status IN (?, ?)",
        (job_type, target_id, *ACTIVE),
    ).fetchone()
    if duplicate:
        return None
    job_id = str(uuid4())
    connection.execute(
        "INSERT INTO jobs (id, project_id, type, target_id, params, created_at) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        (job_id, project_id, job_type, target_id, json.dumps(params), utc_now()),
    )
    sync_target(connection, job_type, target_id, "queued")
    return to_dict(connection.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone())


def recover_interrupted() -> None:
    """Requeue jobs that were running when the process stopped."""
    with get_connection() as connection:
        connection.execute("UPDATE jobs SET status = 'queued' WHERE status = 'running'")


def claim_next() -> dict | None:
    with get_connection() as connection:
        connection.execute("BEGIN IMMEDIATE")
        row = connection.execute(
            "SELECT id FROM jobs WHERE status = 'queued' ORDER BY created_at, rowid LIMIT 1"
        ).fetchone()
        if row is None:
            return None
        connection.execute(
            "UPDATE jobs SET attempts = attempts + 1, started_at = ?, progress = 0 WHERE id = ?",
            (utc_now(), row["id"]),
        )
        set_status(connection, row["id"], "running")
        return to_dict(connection.execute("SELECT * FROM jobs WHERE id = ?", (row["id"],)).fetchone())


class JobContext:
    def __init__(self, job: dict):
        self.job_id = job["id"]

    def _update(self, column: str, value) -> None:
        with get_connection() as connection:
            connection.execute(f"UPDATE jobs SET {column} = ? WHERE id = ?", (value, self.job_id))

    def progress(self, fraction: float) -> None:
        self._update("progress", round(fraction, 3))

    def set_engine_ref(self, reference: str) -> None:
        self._update("engine_ref", reference)

    def check_cancelled(self, on_cancel=None) -> None:
        with get_connection() as connection:
            row = connection.execute(
                "SELECT status FROM jobs WHERE id = ?", (self.job_id,)
            ).fetchone()
        # A missing row means the project or target was deleted.
        if row is None or row["status"] == "cancelled":
            if on_cancel:
                on_cancel()
            raise JobCancelled()


def run_job(job: dict) -> str | None:
    context = JobContext(job)
    job["save_params"] = lambda: context._update("params", json.dumps(job["params"]))
    try:
        HANDLERS[job["type"]](job, context)
        status, error = "succeeded", None
    except JobCancelled:
        return None
    except RetryableJobError as exc:
        retry = job["attempts"] < get_settings().job_max_attempts
        status, error = ("queued" if retry else "failed"), str(exc)
    except JobError as exc:
        status, error = "failed", str(exc)
    except Exception as exc:  # keep the worker alive and record the reason
        logger.exception("Job %s crashed", job["id"])
        status, error = "failed", f"Unexpected error: {type(exc).__name__}: {exc}"

    with get_connection() as connection:
        row = connection.execute("SELECT status FROM jobs WHERE id = ?", (job["id"],)).fetchone()
        if row is None or row["status"] == "cancelled":
            return None
        set_status(connection, job["id"], status, error)
        if status == "succeeded":
            connection.execute("UPDATE jobs SET progress = 1 WHERE id = ?", (job["id"],))
    return status


def run_next_job() -> str | None:
    """Run one job and return how it ended, or None if there was nothing to report."""
    job = claim_next()
    return run_job(job) if job else None


class Worker:
    """One background thread; run a single API process per database."""

    def __init__(self):
        self.stopping = threading.Event()
        self.thread = threading.Thread(target=self.loop, name="job-worker", daemon=True)

    def start(self) -> None:
        recover_interrupted()
        self.thread.start()

    def stop(self) -> None:
        self.stopping.set()
        self.thread.join(timeout=5)

    def loop(self) -> None:
        settings = get_settings()
        while not self.stopping.is_set():
            try:
                outcome = run_next_job()
            except Exception:
                logger.exception("Job worker error")
                outcome = None
            if outcome == "queued":
                # Give an unreachable engine time to come back before retrying.
                self.stopping.wait(settings.job_retry_delay_seconds)
            elif outcome is None:
                self.stopping.wait(settings.worker_poll_seconds)
