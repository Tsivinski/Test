"""
Учёт успешных визуальных ML-инференсов для admin «total_predictions» (model_versions.metadata).
"""
from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session
from sqlalchemy.orm.attributes import flag_modified

from src.models import ModelVersion

logger = logging.getLogger(__name__)


def visual_ml_layer_inference_succeeded(ml_layer: dict[str, Any] | None) -> bool:
    """True, если ONNX/torch-прогон завершился без ошибки и вернул скаляры."""
    if not ml_layer or not ml_layer.get("enabled"):
        return False
    if ml_layer.get("error"):
        return False
    return ml_layer.get("fake_risk") is not None and ml_layer.get("authenticity_score") is not None


def _normalize_model_path(path_str: str) -> str:
    s = (path_str or "").strip()
    if not s:
        return ""
    try:
        p = Path(s).expanduser()
        if p.is_file():
            return str(p.resolve())
        return str(p)
    except OSError:
        return s


def bump_model_version_inference_counter(db: Session, ml_layer: dict[str, Any] | None) -> None:
    """
    Инкрементирует model_metadata['total_predictions'] у подходящей ModelVersion.
    Не вызывает commit — ожидается общая транзакция пайплайна.
    """
    if not visual_ml_layer_inference_succeeded(ml_layer):
        return

    raw_ml = (ml_layer or {}).get("model_path")
    if not raw_ml or not isinstance(raw_ml, str):
        return

    target = _normalize_model_path(raw_ml)
    target_name = Path(raw_ml).name

    candidates: list[ModelVersion] = (
        db.query(ModelVersion)
        .filter(ModelVersion.is_active.is_(True))
        .order_by(ModelVersion.id.desc())
        .all()
    )

    chosen: ModelVersion | None = None
    for mv in candidates:
        db_path = (mv.model_path or "").strip()
        if not db_path:
            continue
        norm_db = _normalize_model_path(db_path)
        if target and norm_db == target:
            chosen = mv
            break
        if target_name and Path(db_path).name == target_name:
            chosen = mv
            break

    if chosen is None:
        for mv in db.query(ModelVersion).order_by(ModelVersion.id.desc()).all():
            db_path = (mv.model_path or "").strip()
            if not db_path:
                continue
            if _normalize_model_path(db_path) == target or Path(db_path).name == target_name:
                chosen = mv
                break

    if chosen is None:
        logger.debug(
            "No model_versions row matched VISUAL inference path %s; skip counter bump",
            raw_ml,
        )
        return

    md: dict[str, Any] = dict(chosen.model_metadata or {})
    prev = int(md.get("total_predictions", 0) or 0)
    md["total_predictions"] = prev + 1

    infer_ms = ml_layer.get("infer_ms")
    if infer_ms is not None:
        try:
            md["inference_time_ms"] = int(round(float(infer_ms)))
        except (TypeError, ValueError):
            pass

    chosen.model_metadata = md
    flag_modified(chosen, "model_metadata")
