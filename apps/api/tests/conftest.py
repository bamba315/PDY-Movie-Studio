"""Point every test at a throwaway database, never the real one."""

import tempfile
from pathlib import Path

from app.services import project_database

# Set before any test module imports app.main, which creates tables on import.
_test_data = tempfile.TemporaryDirectory()
project_database.DATABASE_PATH = Path(_test_data.name) / "test.db"
