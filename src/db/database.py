"""Database connection and session management."""
from sqlalchemy import create_engine
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from typing import AsyncGenerator

from src.core.config import settings

# Синхронный engine (для миграций и синхронных операций)
sync_database_url = settings.DATABASE_URL.replace("+asyncpg", "").replace("+aiosqlite", "")
is_sqlite = sync_database_url.startswith("sqlite:")

sync_engine_kwargs = {
    "echo": settings.DATABASE_ECHO,
    "pool_pre_ping": True,
}
if not is_sqlite:
    sync_engine_kwargs["pool_size"] = 10
    sync_engine_kwargs["max_overflow"] = 20

engine = create_engine(sync_database_url, **sync_engine_kwargs)

# Асинхронный engine (для async операций)
async_engine_kwargs = {
    "echo": settings.DATABASE_ECHO,
    "pool_pre_ping": True,
}
if not settings.DATABASE_URL.startswith("sqlite+aiosqlite:"):
    async_engine_kwargs["pool_size"] = 10
    async_engine_kwargs["max_overflow"] = 20

async_engine = create_async_engine(settings.DATABASE_URL, **async_engine_kwargs)

# SessionLocal для синхронных операций
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

# AsyncSessionLocal для асинхронных операций
AsyncSessionLocal = async_sessionmaker(
    async_engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autocommit=False,
    autoflush=False,
)

# Base для моделей
Base = declarative_base()

# Dependency для FastAPI (синхронная)
def get_db():
    """Получить синхронную сессию БД."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()

# Dependency для FastAPI (асинхронная)
async def get_async_db() -> AsyncGenerator[AsyncSession, None]:
    """Получить асинхронную сессию БД."""
    async with AsyncSessionLocal() as session:
        try:
            yield session
        finally:
            await session.close()

