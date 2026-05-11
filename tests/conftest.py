"""Выставить DATABASE_URL до импорта приложения (изолированный SQLite для pytest)."""
from __future__ import annotations

import os
from pathlib import Path

_test_db_path = Path(__file__).resolve().parent / ".pytest_api.sqlite"
os.environ["DATABASE_URL"] = f"sqlite+aiosqlite:///{_test_db_path}"
