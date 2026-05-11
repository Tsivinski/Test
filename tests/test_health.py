"""Смоук readiness: SQLAlchemy 2 + живая БД после startup init_schema."""
from __future__ import annotations

from fastapi.testclient import TestClient

from src.api.main import app


def test_health_ready_reports_connected_db():
    with TestClient(app) as client:
        response = client.get("/api/v1/health/ready")
    assert response.status_code == 200
    data = response.json()
    assert data.get("status") == "ready"
    assert data.get("database") == "connected"
