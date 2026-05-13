"""Tests for ml_inference_counter service."""
from __future__ import annotations

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from src.db.database import Base
from src.models import Company, ModelVersion, User
from src.services.ml_inference_counter import (
    bump_model_version_inference_counter,
    visual_ml_layer_inference_succeeded,
)


@pytest.fixture
def db_with_model():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)
    db = Session()
    try:
        company = Company(name="Co", is_active=True)
        db.add(company)
        db.commit()
        db.refresh(company)
        user = User(
            email="u@test.local",
            password_hash="x",
            company_id=company.id,
            role="admin",
            is_active=True,
        )
        db.add(user)
        model = ModelVersion(
            model_name="Vision",
            version="1",
            model_type="pytorch",
            model_path="/tmp/model.pt",
            status="active",
            is_active=True,
            model_metadata={"inference_time_ms": 40, "total_predictions": 7},
        )
        db.add(model)
        db.commit()
        db.refresh(model)
        yield db, model
    finally:
        db.close()


def test_visual_ml_layer_inference_succeeded_positive():
    ml = {
        "enabled": True,
        "model_path": "/x/model.onnx",
        "fake_risk": 0.2,
        "authenticity_score": 0.8,
        "infer_ms": 12.3,
    }
    assert visual_ml_layer_inference_succeeded(ml) is True


@pytest.mark.parametrize(
    "ml",
    [
        None,
        {},
        {"enabled": False, "fake_risk": 1.0, "authenticity_score": 0.0},
        {"enabled": True, "error": "x", "fake_risk": 0.1, "authenticity_score": 0.9},
        {"enabled": True, "fake_risk": None, "authenticity_score": 0.9},
    ],
)
def test_visual_ml_layer_inference_succeeded_negative(ml):
    assert visual_ml_layer_inference_succeeded(ml) is False


def test_bump_increments_total_predictions(db_with_model):
    db, model = db_with_model
    ml = {
        "enabled": True,
        "model_path": "/tmp/model.pt",
        "fake_risk": 0.1,
        "authenticity_score": 0.9,
        "infer_ms": 55.7,
    }
    bump_model_version_inference_counter(db, ml)
    db.commit()
    db.refresh(model)
    assert model.model_metadata["total_predictions"] == 8
    assert model.model_metadata["inference_time_ms"] == 56


def test_bump_noop_when_disabled(db_with_model):
    db, model = db_with_model
    bump_model_version_inference_counter(db, {"enabled": False})
    db.commit()
    db.refresh(model)
    assert model.model_metadata["total_predictions"] == 7
