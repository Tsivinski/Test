"""Создание таблиц ORM при старте API (пустая БД / локальная разработка)."""
from __future__ import annotations

import logging

from sqlalchemy import inspect, text

from src.db.database import Base, engine

logger = logging.getLogger(__name__)


def _sqlite_add_column_if_missing(table: str, column: str, ddl_type: str) -> None:
    if engine.dialect.name != "sqlite":
        return
    try:
        insp = inspect(engine)
        if table not in insp.get_table_names():
            return
        cols = {c["name"] for c in insp.get_columns(table)}
        if column in cols:
            return
        with engine.begin() as conn:
            conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {column} {ddl_type}"))
        logger.info("SQLite: added column %s.%s", table, column)
    except Exception as e:
        logger.warning("SQLite lightweight migrate skipped: %s", e)


def init_schema() -> None:
    """Регистрирует все модели и вызывает metadata.create_all на синхронном engine."""
    import src.models  # noqa: F401 — side effect: регистрация таблиц в Base.metadata

    Base.metadata.create_all(bind=engine)
    # create_all не добавляет колонки к существующим таблицам — докручиваем для локального SQLite
    _sqlite_add_column_if_missing("documents", "thumbnail_path", "TEXT")
    _sqlite_add_column_if_missing("documents", "content_phash", "VARCHAR(40)")
    logger.info("Database tables ensured (create_all), dialect=%s", engine.dialect.name)
