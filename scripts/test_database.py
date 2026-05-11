#!/usr/bin/env python3
# scripts/test_database.py
import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.core.config import settings
from sqlalchemy import create_engine, text

async def test_connection():
    try:
        if "postgresql" in settings.DATABASE_URL:
            from sqlalchemy.ext.asyncio import create_async_engine
            engine = create_async_engine(settings.DATABASE_URL)
            async with engine.connect() as conn:
                result = await conn.execute(text("SELECT version()"))
                version = result.fetchone()[0]
                print(f"✅ PostgreSQL подключен: {version}")
            await engine.dispose()
        elif "sqlite" in settings.DATABASE_URL:
            sync_url = settings.DATABASE_URL.replace("+aiosqlite", "").replace("sqlite+aiosqlite", "sqlite")
            engine = create_engine(sync_url)
            with engine.connect() as conn:
                result = conn.execute(text("SELECT sqlite_version()"))
                version = result.fetchone()[0]
                print(f"✅ SQLite подключен: версия {version}")
        else:
            print("❌ Неизвестный тип БД")
            return False
        return True
    except Exception as e:
        print(f"❌ Ошибка подключения: {e}")
        import traceback
        traceback.print_exc()
        return False

if __name__ == "__main__":
    success = asyncio.run(test_connection())
    sys.exit(0 if success else 1)
