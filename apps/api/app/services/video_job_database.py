import sqlite3
from contextlib import contextmanager
from pathlib import Path

from app.core.config import get_settings


def _path() -> Path:
    return get_settings().data_dir / "video_jobs.sqlite"


@contextmanager
def get_connection():
    path = _path()
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(path, timeout=30)
    connection.row_factory = sqlite3.Row
    try:
        yield connection
        connection.commit()
    finally:
        connection.close()


def initialize():
    with get_connection() as connection:
        connection.execute(
            """
            CREATE TABLE IF NOT EXISTS video_jobs (
                job_id TEXT PRIMARY KEY,
                prompt TEXT NOT NULL,
                size TEXT NOT NULL,
                music_identifier TEXT NOT NULL DEFAULT '',
                music_file_name TEXT NOT NULL DEFAULT '',
                music_start_seconds REAL NOT NULL DEFAULT 0,
                status TEXT NOT NULL,
                output_file TEXT NOT NULL DEFAULT '',
                error TEXT NOT NULL DEFAULT ''
            )
            """
        )


def insert_job(job_id: str, prompt: str, size: str, music_identifier: str,
               music_file_name: str, music_start_seconds: float) -> None:
    with get_connection() as connection:
        connection.execute(
            "INSERT INTO video_jobs VALUES (?, ?, ?, ?, ?, ?, 'queued', '', '')",
            (job_id, prompt, size, music_identifier, music_file_name,
             music_start_seconds),
        )


def get_job(job_id: str) -> dict | None:
    with get_connection() as connection:
        row = connection.execute(
            "SELECT * FROM video_jobs WHERE job_id = ?", (job_id,)
        ).fetchone()
        return dict(row) if row else None


def update_job(job_id: str, **changes) -> None:
    allowed = {"status", "output_file", "error"}
    values = {key: value for key, value in changes.items() if key in allowed}
    if not values:
        return
    fields = ", ".join(f"{key} = ?" for key in values)
    with get_connection() as connection:
        connection.execute(
            f"UPDATE video_jobs SET {fields} WHERE job_id = ?",
            (*values.values(), job_id),
        )


def resumable_jobs() -> list[dict]:
    with get_connection() as connection:
        rows = connection.execute(
            "SELECT * FROM video_jobs WHERE status IN ('queued','downloading','running')"
        ).fetchall()
        return [dict(row) for row in rows]
