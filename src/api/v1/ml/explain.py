"""XAI endpoint using persisted pipeline output only."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from src.api.dependencies.auth import get_current_user
from src.db.database import get_db
from src.models import Document, User

router = APIRouter(prefix="/ml/explain", tags=["ml", "xai"])


def _normalize_explainability(document: Document) -> dict[str, Any]:
    data = document.explainability_data if isinstance(document.explainability_data, dict) else {}
    regions = data.get("regions")
    feature_importance = data.get("feature_importance")
    confidence_explanation = data.get("confidence_explanation")
    source = data.get("source")
    attention_overlay = data.get("attention_overlay_base64")
    fallback_reason = data.get("fallback_reason")
    quality_metrics = data.get("quality_metrics")

    if not isinstance(regions, list):
        regions = []
    if not isinstance(feature_importance, list):
        feature_importance = []
    if not isinstance(confidence_explanation, dict):
        confidence_explanation = {}
    if not isinstance(source, str) or not source:
        source = "rules-only-fallback" if regions else "unavailable"
    if not isinstance(attention_overlay, str) or not attention_overlay.strip():
        attention_overlay = None
    if not isinstance(fallback_reason, str) or not fallback_reason.strip():
        fallback_reason = None
    if not isinstance(quality_metrics, dict):
        quality_metrics = {}
    overlay_version = data.get("heatmap_overlay_version")
    if isinstance(overlay_version, str) and overlay_version.strip().isdigit():
        overlay_version = int(overlay_version.strip())
    if not isinstance(overlay_version, int):
        overlay_version = None

    saliency_stats = data.get("saliency_stats")
    if not isinstance(saliency_stats, dict):
        saliency_stats = None
    heatmap_legend_note = data.get("heatmap_legend_note")
    if not isinstance(heatmap_legend_note, str) or not heatmap_legend_note.strip():
        heatmap_legend_note = None

    ow = data.get("overlay_reference_width")
    oh = data.get("overlay_reference_height")
    overlay_w = int(ow) if isinstance(ow, (int, float)) and int(ow) > 0 else None
    overlay_h = int(oh) if isinstance(oh, (int, float)) and int(oh) > 0 else None
    if isinstance(ow, str) and ow.strip().isdigit():
        overlay_w = int(ow.strip())
    if isinstance(oh, str) and oh.strip().isdigit():
        overlay_h = int(oh.strip())
    if overlay_w is not None and overlay_w < 1:
        overlay_w = None
    if overlay_h is not None and overlay_h < 1:
        overlay_h = None

    # Additional real sources from document for transparency.
    visual = document.visual_analysis if isinstance(document.visual_analysis, dict) else {}
    extraction = document.extraction_summary if isinstance(document.extraction_summary, dict) else {}

    return {
        "document_id": document.document_id,
        "regions": regions,
        "feature_importance": feature_importance,
        "confidence_explanation": confidence_explanation,
        "source": source,
        "attention_overlay_base64": attention_overlay,
        "fallback_reason": fallback_reason,
        "quality_metrics": quality_metrics,
        "heatmap_overlay_version": overlay_version,
        "saliency_stats": saliency_stats,
        "heatmap_legend_note": heatmap_legend_note,
        "overlay_reference_width": overlay_w,
        "overlay_reference_height": overlay_h,
        "has_visual_signals": bool(visual),
        "verdicts_count": len(extraction.get("verdicts", []) if isinstance(extraction.get("verdicts"), list) else []),
        "updated_at": document.updated_at.isoformat() if document.updated_at else None,
    }


@router.get("/{document_id}")
async def get_document_explanation(
    document_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> dict[str, Any]:
    document = db.query(Document).filter(Document.document_id == document_id).first()
    if not document:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Document not found")

    if current_user.role != "admin" and document.company_id != current_user.company_id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied to this document")

    return _normalize_explainability(document)

