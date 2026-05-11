#!/usr/bin/env python3
"""Проверка наличия ключевых таблиц ORM для текущего DATABASE_URL.

Запуск из корня репозитория (тот же .env, что у API):
  python scripts/check_db_schema.py

Код выхода: 0 — все таблицы есть; 1 — ошибка подключения или отсутствуют таблицы.
"""
from __future__ import annotations

import sys
from pathlib import Path

# Корень репозитория на PYTHONPATH
ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from sqlalchemy import inspect  # noqa: E402

from src.db.database import engine  # noqa: E402


REQUIRED_TABLES = ("documents", "users", "companies")


def main() -> int:
    try:
        insp = inspect(engine)
        existing = set(insp.get_table_names())
    except Exception as e:
        print(f"DB connection failed: {e}", file=sys.stderr)
        return 1

    missing = [t for t in REQUIRED_TABLES if t not in existing]
    if missing:
        print(
            f"Missing tables {missing}. "
            "Start FastAPI once (init_schema) or run: alembic upgrade head",
            file=sys.stderr,
        )
        print(f"DATABASE_URL (sync): {engine.url}", file=sys.stderr)
        return 1

    print(f"OK: found {', '.join(REQUIRED_TABLES)}")
    print(f"URL: {engine.url}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
