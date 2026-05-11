"""JSON-поля: на PostgreSQL — JSONB, на SQLite и прочих — JSON."""
from sqlalchemy import JSON
from sqlalchemy.dialects.postgresql import JSONB

JsonData = JSON().with_variant(JSONB(), "postgresql")
