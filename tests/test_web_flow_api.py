"""
API-сценарии, соответствующие проверкам веб-UI (auth, документы, экспорт, скачивание, аналитика).
Браузер и WebSocket здесь не покрываются — см. docs/web_verification.md.
"""
from __future__ import annotations

import time
import uuid
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from src.api.main import app
from src.db.database import SessionLocal
from src.models import Document, User
from src.models.enums import AuthenticityStatus, ProcessingStatus
from src.services.file_storage import FileStorageService


@pytest.fixture
def client() -> TestClient:
    with TestClient(app) as c:
        yield c


@pytest.fixture
def user_with_document(client: TestClient, tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    """Зарегистрированный пользователь + один документ на диске в изолированном upload dir."""
    import src.api.v1.documents.upload as upload_mod

    email = f"wf_{uuid.uuid4().hex[:10]}@example.com"
    password = "secret1234"
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": password,
            "company_name": "QA Web Flow Co",
        },
    )
    assert reg.status_code == 201, reg.text
    body = reg.json()
    token = body["access_token"]
    uid = body["user"]["id"]

    svc = FileStorageService(str(tmp_path / "uploads"))
    old_storage = upload_mod.file_storage
    upload_mod.file_storage = svc

    db = SessionLocal()
    try:
        user = db.get(User, uid)
        assert user is not None
        cid = user.company_id
        doc_uuid = f"pytest-{uuid.uuid4().hex[:8]}"
        rel = Path("documents") / str(cid) / str(uid) / doc_uuid / "file.pdf"
        rel_posix = rel.as_posix()
        full = svc.storage_root / rel_posix
        full.parent.mkdir(parents=True, exist_ok=True)
        full.write_bytes(b"%PDF-1.4 pytest")

        doc = Document(
            document_id=doc_uuid,
            user_id=uid,
            company_id=cid,
            filename="file.pdf",
            original_filename="file.pdf",
            file_path=rel_posix,
            file_size=len(b"%PDF-1.4 pytest"),
            status=ProcessingStatus.COMPLETED.value,
            authenticity_status=AuthenticityStatus.AUTHENTIC.value,
            authenticity_score=Decimal("0.9500"),
            extracted_bank="SeedBank",
            processing_time_ms=1800,
        )
        db.add(doc)
        db.commit()
    finally:
        db.close()

    headers = {"Authorization": f"Bearer {token}"}
    try:
        yield {
            "headers": headers,
            "email": email,
            "password": password,
            "document_id": doc_uuid,
            "user_id": uid,
        }
    finally:
        upload_mod.file_storage = old_storage


def test_register_returns_tokens(client: TestClient) -> None:
    email = f"reg_{uuid.uuid4().hex[:10]}@example.com"
    r = client.post(
        "/api/v1/auth/register",
        json={"email": email, "password": "secret1234", "company_name": "Co"},
    )
    assert r.status_code == 201
    data = r.json()
    assert "access_token" in data and "refresh_token" in data
    assert data["user"]["email"] == email


def test_login_success_after_register(client: TestClient, user_with_document: dict) -> None:
    # Иначе refresh JWT совпадает с выданным при регистрации в ту же секунду → коллизия token_hash.
    time.sleep(1.1)
    r = client.post(
        "/api/v1/auth/login",
        json={"email": user_with_document["email"], "password": user_with_document["password"]},
    )
    assert r.status_code == 200
    assert r.json()["access_token"]


def test_login_invalid_password(client: TestClient, user_with_document: dict) -> None:
    r = client.post(
        "/api/v1/auth/login",
        json={"email": user_with_document["email"], "password": "wrong-password"},
    )
    assert r.status_code == 401


def test_documents_list_contains_seed(client: TestClient, user_with_document: dict) -> None:
    r = client.get("/api/v1/documents", headers=user_with_document["headers"])
    assert r.status_code == 200
    data = r.json()
    ids = {item.get("document_id") or item.get("id") for item in data.get("items", [])}
    assert user_with_document["document_id"] in ids


def test_export_csv_download(client: TestClient, user_with_document: dict) -> None:
    r = client.get("/api/v1/export/documents/csv", headers=user_with_document["headers"])
    assert r.status_code == 200
    assert "text/csv" in (r.headers.get("content-type") or "")
    assert len(r.content) > 0


def test_export_json_download(client: TestClient, user_with_document: dict) -> None:
    r = client.get("/api/v1/export/documents/json", headers=user_with_document["headers"])
    assert r.status_code == 200
    assert len(r.content) > 0


def test_download_document_file(client: TestClient, user_with_document: dict) -> None:
    did = user_with_document["document_id"]
    r = client.get(f"/api/v1/documents/{did}/download", headers=user_with_document["headers"])
    assert r.status_code == 200
    assert r.content.startswith(b"%PDF")


def test_analytics_overview_keys_and_mock_processing_time(
    client: TestClient, user_with_document: dict
) -> None:
    r = client.get(
        "/api/v1/analytics/overview",
        headers=user_with_document["headers"],
        params={"date_from": "2000-01-01"},
    )
    assert r.status_code == 200
    data = r.json()
    for key in (
        "total_documents",
        "documents_today",
        "success_rate",
        "average_processing_time",
        "status_distribution",
        "authenticity_distribution",
        "top_banks",
    ):
        assert key in data
    # Среднее время — по processing_time_ms у completed (см. analytics_compute); в фикстуре 1800 ms → 1.8 с.
    assert data["average_processing_time"] == 1.8


def test_analytics_trends_custom_date_range(client: TestClient, user_with_document: dict) -> None:
    t = date.today()
    past = t - timedelta(days=7)
    r = client.get(
        "/api/v1/analytics/trends",
        headers=user_with_document["headers"],
        params={"date_from": past.isoformat(), "date_to": t.isoformat()},
    )
    assert r.status_code == 200
    data = r.json()
    assert data["period"] == "custom"
    assert "time_series" in data
    assert isinstance(data["time_series"], list)


def test_analytics_export_report_forbidden_for_regular_user(
    client: TestClient, user_with_document: dict
) -> None:
    r = client.get(
        "/api/v1/analytics/export/report",
        headers=user_with_document["headers"],
        params={
            "date_from": "2000-01-01",
            "date_to": "2099-12-31",
            "report_format": "json",
        },
    )
    assert r.status_code == 403


def test_analytics_export_report_ok_for_admin(
    client: TestClient, user_with_document: dict
) -> None:
    db = SessionLocal()
    try:
        u = db.get(User, user_with_document["user_id"])
        assert u is not None
        u.role = "admin"
        db.commit()
    finally:
        db.close()
    r = client.get(
        "/api/v1/analytics/export/report",
        headers=user_with_document["headers"],
        params={
            "date_from": "2000-01-01",
            "date_to": "2099-12-31",
            "report_format": "json",
        },
    )
    assert r.status_code == 200
    assert len(r.content) > 20
    assert "application/json" in (r.headers.get("content-type") or "")


def test_analytics_export_report_pdf_for_admin(
    client: TestClient, user_with_document: dict
) -> None:
    db = SessionLocal()
    try:
        u = db.get(User, user_with_document["user_id"])
        assert u is not None
        u.role = "admin"
        db.commit()
    finally:
        db.close()
    r = client.get(
        "/api/v1/analytics/export/report",
        headers=user_with_document["headers"],
        params={
            "date_from": "2000-01-01",
            "date_to": "2099-12-31",
            "report_format": "pdf",
        },
    )
    assert r.status_code == 200
    assert r.content.startswith(b"%PDF")
    ct = r.headers.get("content-type") or ""
    assert "pdf" in ct.lower()


def test_documents_bank_filter_matches_seed(client: TestClient, user_with_document: dict) -> None:
    r = client.get(
        "/api/v1/documents",
        headers=user_with_document["headers"],
        params={"bank_name": "SeedBank"},
    )
    assert r.status_code == 200
    items = r.json().get("items", [])
    assert len(items) >= 1
    assert all(
        (it.get("bank_name") or it.get("extracted_bank") or "") == "SeedBank" for it in items
    )
