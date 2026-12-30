from app.services.project_database import get_connection

def initialize_pipeline_database():
    with get_connection() as connection:
        connection.execute("""
            CREATE TABLE IF NOT EXISTS screenplays (
                id TEXT PRIMARY KEY,
                project_id TEXT NOT NULL UNIQUE,
                content TEXT NOT NULL DEFAULT '',
                updated_at TEXT NOT NULL,
                FOREIGN KEY(project_id) REFERENCES projects(id)
            )
        """)

        connection.execute("""
            CREATE TABLE IF NOT EXISTS scenes (
                id TEXT PRIMARY KEY,
                project_id TEXT NOT NULL,
                scene_number INTEGER NOT NULL,
                title TEXT NOT NULL,
                location TEXT NOT NULL DEFAULT '',
                summary TEXT NOT NULL DEFAULT '',
                duration_seconds INTEGER,
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                UNIQUE(project_id, scene_number),
                FOREIGN KEY(project_id) REFERENCES projects(id)
            )
        """)
