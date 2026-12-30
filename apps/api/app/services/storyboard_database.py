from app.services.project_database import get_connection


def initialize_storyboard_database() -> None:
    with get_connection() as connection:
        connection.execute("""
            CREATE TABLE IF NOT EXISTS storyboard_panels (
                id TEXT PRIMARY KEY,
                project_id TEXT NOT NULL,
                shot_id TEXT NOT NULL,
                panel_number INTEGER NOT NULL,
                title TEXT NOT NULL,
                description TEXT NOT NULL DEFAULT '',
                visual_prompt TEXT NOT NULL DEFAULT '',
                camera_framing TEXT NOT NULL DEFAULT '',
                image_path TEXT,
                status TEXT NOT NULL DEFAULT 'planned',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                UNIQUE(shot_id, panel_number),
                FOREIGN KEY (project_id) REFERENCES projects(id),
                FOREIGN KEY (shot_id) REFERENCES shots(id)
            )
        """)

        connection.execute("""
            CREATE INDEX IF NOT EXISTS idx_storyboard_project
            ON storyboard_panels(project_id)
        """)

        connection.commit()
