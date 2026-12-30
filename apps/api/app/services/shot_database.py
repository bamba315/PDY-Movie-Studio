from app.services.project_database import get_connection


def initialize_shot_database() -> None:
    with get_connection() as connection:
        connection.execute("""
            CREATE TABLE IF NOT EXISTS shots (
                id TEXT PRIMARY KEY,
                scene_id TEXT NOT NULL,
                shot_number INTEGER NOT NULL,
                title TEXT NOT NULL,
                description TEXT NOT NULL DEFAULT '',
                camera_angle TEXT NOT NULL DEFAULT '',
                visual_prompt TEXT NOT NULL DEFAULT '',
                duration_seconds INTEGER,
                status TEXT NOT NULL DEFAULT 'planned',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                UNIQUE(scene_id, shot_number),
                FOREIGN KEY(scene_id) REFERENCES scenes(id)
            )
        """)

        connection.execute("""
            CREATE INDEX IF NOT EXISTS idx_shots_scene
            ON shots(scene_id)
        """)

        connection.commit()
