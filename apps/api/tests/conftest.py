"""Point every test at throwaway storage, never the real database or media."""

import tempfile
from pathlib import Path

import pytest

from app.core.config import get_settings
from app.services import project_database

# Set before any test module imports app.main, which creates tables on import.
_test_data = tempfile.TemporaryDirectory()
project_database.DATABASE_PATH = Path(_test_data.name) / "test.db"

settings = get_settings()
settings.media_root = Path(_test_data.name) / "media"
settings.worker_enabled = False
settings.worker_poll_seconds = 0.01


@pytest.fixture
def empty_queue():
    with project_database.get_connection() as connection:
        connection.execute("DELETE FROM jobs")
