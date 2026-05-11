"""Admin endpoints for ML model management."""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List, Dict, Any
from datetime import datetime

from src.db.database import get_db
from src.models import User, ModelVersion
from src.api.dependencies.auth import get_current_user
from src.api.dependencies.rbac import require_role

router = APIRouter(prefix="/admin/models", tags=["admin", "models"])


@router.get("/")
async def list_models(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("admin"))
):
    """
    List all ML model versions.
    
    Admin only.
    """
    models = db.query(ModelVersion).order_by(ModelVersion.created_at.desc()).all()
    
    return {
        "models": [
            {
                "id": model.id,
                "name": model.name,
                "version": model.version,
                "model_type": model.model_type,
                "is_active": model.is_active,
                "accuracy": model.accuracy,
                "precision": model.precision,
                "recall": model.recall,
                "f1_score": model.f1_score,
                "inference_time_ms": model.inference_time_ms,
                "total_predictions": model.total_predictions,
                "created_at": model.created_at.isoformat() if model.created_at else None,
                "activated_at": model.activated_at.isoformat() if model.activated_at else None,
            }
            for model in models
        ],
        "total": len(models),
        "active_count": sum(1 for m in models if m.is_active),
    }


@router.get("/{model_id}")
async def get_model_details(
    model_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("admin"))
):
    """Get detailed information about a specific model."""
    model = db.query(ModelVersion).filter(ModelVersion.id == model_id).first()
    
    if not model:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Model not found"
        )
    
    return {
        "id": model.id,
        "name": model.name,
        "version": model.version,
        "model_type": model.model_type,
        "is_active": model.is_active,
        "metrics": {
            "accuracy": model.accuracy,
            "precision": model.precision,
            "recall": model.recall,
            "f1_score": model.f1_score,
        },
        "performance": {
            "inference_time_ms": model.inference_time_ms,
            "total_predictions": model.total_predictions,
        },
        "configuration": model.config,
        "training_params": model.training_params,
        "created_at": model.created_at.isoformat() if model.created_at else None,
        "activated_at": model.activated_at.isoformat() if model.activated_at else None,
    }


@router.post("/{model_id}/activate")
async def activate_model(
    model_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("admin"))
):
    """
    Activate a model (deactivates all others of the same type).
    
    Admin only.
    """
    model = db.query(ModelVersion).filter(ModelVersion.id == model_id).first()
    
    if not model:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Model not found"
        )
    
    # Deactivate all models of the same type
    db.query(ModelVersion).filter(
        ModelVersion.model_type == model.model_type,
        ModelVersion.is_active == True
    ).update({"is_active": False})
    
    # Activate this model
    model.is_active = True
    model.activated_at = datetime.utcnow()
    
    db.commit()
    db.refresh(model)
    
    return {
        "message": f"Model {model.name} v{model.version} activated",
        "model_id": model.id,
        "is_active": model.is_active,
    }


@router.post("/{model_id}/deactivate")
async def deactivate_model(
    model_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("admin"))
):
    """
    Deactivate a model.
    
    Admin only.
    """
    model = db.query(ModelVersion).filter(ModelVersion.id == model_id).first()
    
    if not model:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Model not found"
        )
    
    model.is_active = False
    db.commit()
    
    return {
        "message": f"Model {model.name} v{model.version} deactivated",
        "model_id": model.id,
        "is_active": model.is_active,
    }


@router.get("/{model_id}/metrics")
async def get_model_metrics(
    model_id: int,
    period: str = "7d",
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("admin"))
):
    """
    Get performance metrics for a model over time.
    
    Admin only.
    """
    model = db.query(ModelVersion).filter(ModelVersion.id == model_id).first()
    
    if not model:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Model not found"
        )
    
    # Mock time-series data - replace with real metrics tracking
    return {
        "model_id": model_id,
        "period": period,
        "metrics": {
            "accuracy_over_time": [
                {"date": "2024-03-20", "accuracy": 0.92},
                {"date": "2024-03-21", "accuracy": 0.93},
                {"date": "2024-03-22", "accuracy": 0.94},
            ],
            "inference_time_over_time": [
                {"date": "2024-03-20", "time_ms": 45},
                {"date": "2024-03-21", "time_ms": 43},
                {"date": "2024-03-22", "time_ms": 42},
            ],
            "predictions_per_day": [
                {"date": "2024-03-20", "count": 120},
                {"date": "2024-03-21", "count": 135},
                {"date": "2024-03-22", "count": 142},
            ],
        },
        "current_metrics": {
            "accuracy": model.accuracy,
            "precision": model.precision,
            "recall": model.recall,
            "f1_score": model.f1_score,
            "inference_time_ms": model.inference_time_ms,
        },
    }

