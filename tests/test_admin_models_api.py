from __future__ import annotations

from datetime import datetime, timedelta

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from src.db.database import Base
from src.models import Company, Document, ModelVersion, User
from src.models.enums import ProcessingStatus
from fastapi import HTTPException

from src.api.v1.admin.models import (
    PLACEHOLDER_MODEL_ID,
    activate_model,
    list_models,
    get_model_metrics,
)


@pytest.fixture
def admin_db():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)
    db = Session()
    try:
        company = Company(name="AdminCo", is_active=True)
        db.add(company)
        db.commit()
        db.refresh(company)
        admin = User(
            email="admin@test.local",
            password_hash="x",
            company_id=company.id,
            role="admin",
            is_active=True,
        )
        db.add(admin)
        model = ModelVersion(
            model_name="Vision Main",
            version="1.0.0",
            model_type="pytorch",
            model_path="/tmp/model.pt",
            status="active",
            is_active=True,
            accuracy=0.91,
            precision=0.9,
            recall=0.89,
            f1_score=0.88,
            model_metadata={"inference_time_ms": 42, "total_predictions": 123},
        )
        db.add(model)
        db.commit()
        db.refresh(admin)
        db.refresh(model)
        yield db, admin, model
    finally:
        db.close()


@pytest.fixture
def admin_db_no_models():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)
    db = Session()
    try:
        company = Company(name="EmptyModelsCo", is_active=True)
        db.add(company)
        db.commit()
        db.refresh(company)
        admin = User(
            email="admin-empty@test.local",
            password_hash="x",
            company_id=company.id,
            role="admin",
            is_active=True,
        )
        db.add(admin)
        db.commit()
        db.refresh(admin)
        yield db, admin
    finally:
        db.close()


@pytest.mark.asyncio
async def test_list_models_returns_real_fields(admin_db):
    db, admin, model = admin_db
    payload = await list_models(db=db, current_user=admin)
    assert payload["total"] == 1
    row = payload["models"][0]
    assert row["name"] == model.model_name
    assert row["model_type"] == model.model_type
    assert row["inference_time_ms"] == 42
    assert row["total_predictions"] == 123
    assert row["accuracy"] == pytest.approx(0.91)
    assert row["is_placeholder"] is False


@pytest.mark.asyncio
async def test_list_models_returns_placeholder_when_empty(admin_db_no_models):
    db, admin = admin_db_no_models
    payload = await list_models(db=db, current_user=admin)
    assert payload["total"] == 1
    assert payload["active_count"] == 1
    row = payload["models"][0]
    assert row["id"] == PLACEHOLDER_MODEL_ID
    assert row["name"] == "Check Verification Model"
    assert row["accuracy"] == pytest.approx(0.96)
    assert row["status"] == "active"
    assert row["is_placeholder"] is True


@pytest.mark.asyncio
async def test_activate_placeholder_raises_400(admin_db_no_models):
    db, admin = admin_db_no_models
    with pytest.raises(HTTPException) as exc:
        await activate_model(model_id=PLACEHOLDER_MODEL_ID, db=db, current_user=admin)
    assert exc.value.status_code == 400


@pytest.mark.asyncio
async def test_get_model_metrics_uses_db_aggregates(admin_db):
    db, admin, model = admin_db
    # Add one document row to ensure predictions_per_day is populated.
    doc = Document(
        document_id="doc_metrics_1",
        user_id=admin.id,
        company_id=admin.company_id,
        filename="a.pdf",
        original_filename="a.pdf",
        file_path="/tmp/a.pdf",
        file_size=10,
        status=ProcessingStatus.COMPLETED.value,
        created_at=datetime.utcnow() - timedelta(days=1),
    )
    db.add(doc)
    db.commit()

    payload = await get_model_metrics(model_id=model.id, period="7d", db=db, current_user=admin)
    assert payload["model_id"] == model.id
    assert "metrics" in payload
    assert isinstance(payload["metrics"]["predictions_per_day"], list)
    assert payload["current_metrics"]["inference_time_ms"] == 42
