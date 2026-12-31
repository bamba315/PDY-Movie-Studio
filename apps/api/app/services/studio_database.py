"""Tables for production assets, generation jobs and stored media."""

from app.services.project_database import get_connection


def initialize_studio_database() -> None:
    with get_connection() as connection:
        connection.executescript("""
            CREATE TABLE IF NOT EXISTS assets (
                id TEXT PRIMARY KEY,
                project_id TEXT NOT NULL REFERENCES projects(id),
                kind TEXT NOT NULL,
                name TEXT NOT NULL,
                description TEXT NOT NULL DEFAULT '',
                visual_prompt TEXT NOT NULL DEFAULT '',
                status TEXT NOT NULL DEFAULT 'planned',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                UNIQUE(project_id, kind, name)
            );

            CREATE TABLE IF NOT EXISTS jobs (
                id TEXT PRIMARY KEY,
                project_id TEXT NOT NULL REFERENCES projects(id),
                type TEXT NOT NULL,
                target_id TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'queued',
                progress REAL NOT NULL DEFAULT 0,
                params TEXT NOT NULL DEFAULT '{}',
                engine_ref TEXT,
                error TEXT,
                attempts INTEGER NOT NULL DEFAULT 0,
                created_at TEXT NOT NULL,
                started_at TEXT,
                finished_at TEXT
            );
            CREATE INDEX IF NOT EXISTS idx_jobs_status ON jobs(status, created_at);

            CREATE TABLE IF NOT EXISTS media (
                id TEXT PRIMARY KEY,
                project_id TEXT NOT NULL REFERENCES projects(id),
                owner_type TEXT NOT NULL,
                owner_id TEXT NOT NULL,
                kind TEXT NOT NULL,
                name TEXT NOT NULL,
                path TEXT NOT NULL,
                size_bytes INTEGER NOT NULL,
                job_id TEXT,
                created_at TEXT NOT NULL
            );
            CREATE INDEX IF NOT EXISTS idx_media_owner ON media(owner_type, owner_id);

            CREATE TABLE IF NOT EXISTS audio_cues (
                id TEXT PRIMARY KEY,
                project_id TEXT NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
                shot_id TEXT REFERENCES shots(id) ON DELETE CASCADE,
                character_id TEXT REFERENCES characters(id) ON DELETE SET NULL,
                kind TEXT NOT NULL,
                text TEXT NOT NULL,
                lyrics TEXT NOT NULL DEFAULT '',
                voice TEXT NOT NULL DEFAULT '',
                speed REAL NOT NULL DEFAULT 1.0,
                seconds REAL,
                bpm INTEGER,
                start_offset REAL NOT NULL DEFAULT 0,
                volume REAL NOT NULL DEFAULT 1.0,
                status TEXT NOT NULL DEFAULT 'planned',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL
            );
        """)

        # Databases created before characters had a voice.
        columns = {row["name"] for row in connection.execute("PRAGMA table_info(characters)")}
        if "voice" not in columns:
            connection.execute("ALTER TABLE characters ADD COLUMN voice TEXT NOT NULL DEFAULT ''")

        # Databases created before productions had a look and a video engine.
        columns = {row["name"] for row in connection.execute("PRAGMA table_info(projects)")}
        for name, default in (("visual_style", ""), ("video_engine", "wan")):
            if name not in columns:
                connection.execute(
                    f"ALTER TABLE projects ADD COLUMN {name} TEXT NOT NULL DEFAULT '{default}'"
                )
