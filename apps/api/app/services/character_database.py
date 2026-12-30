import sqlite3
from uuid import uuid4
from datetime import datetime, timezone

from app.services.project_database import get_connection


def initialize_character_database():
    with get_connection() as connection:
        connection.execute("""
            CREATE TABLE IF NOT EXISTS characters (
                id TEXT PRIMARY KEY,
                project_id TEXT NOT NULL,
                name TEXT NOT NULL,
                role TEXT NOT NULL DEFAULT 'supporting',
                description TEXT NOT NULL DEFAULT '',
                visual_prompt TEXT NOT NULL DEFAULT '',
                voice_description TEXT NOT NULL DEFAULT '',
                created_at TEXT NOT NULL,
                updated_at TEXT NOT NULL,
                FOREIGN KEY (project_id) REFERENCES projects(id),
                UNIQUE(project_id, name)
            )
        """)
