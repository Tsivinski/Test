"""Persist Telegram PDF processing results as Document rows for the REST API."""

from __future__ import annotations

import hashlib
import logging
import os
import secrets
from decimal import Decimal
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

from src.db.database import SessionLocal
from src.models import Document
from src.models.enums import AuthenticityStatus, ProcessingStatus
from src.verification.verdict_registry import VerdictCode

logger = logging.getLogger(__name__)


def _sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _verdicts_to_authenticity(verdicts: Any, metadata: Any, fields: Any) -> Tuple[str, Decimal]:
    """Map parser output to Document authenticity_status + score (DB constraint)."""
    for src in (metadata, fields):
        if isinstance(src, dict):
            ru = src.get("authenticity") or src.get("подлинность")
            if isinstance(ru, str):
                ru = ru.strip()
                if "Оригинал" in ru:
                    return AuthenticityStatus.AUTHENTIC.value, Decimal("0.92")
                if "Поддел" in ru or "Поддельн" in ru:
                    return AuthenticityStatus.FAKE.value, Decimal("0.18")
                if "Подозр" in ru:
                    return AuthenticityStatus.SUSPICIOUS.value, Decimal("0.48")
    if not verdicts:
        return AuthenticityStatus.AUTHENTIC.value, Decimal("0.88")
    joined = " ".join(str(v).lower() for v in verdicts)
    if "поддел" in joined or "fake" in joined:
        return AuthenticityStatus.FAKE.value, Decimal("0.22")
    if "подозр" in joined or "suspicious" in joined:
        return AuthenticityStatus.SUSPICIOUS.value, Decimal("0.45")
    return AuthenticityStatus.SUSPICIOUS.value, Decimal("0.52")


def _enrich_result_for_notify(result: Dict[str, Any], auth_status: str, score: Decimal) -> None:
    """Keys expected by send_processing_result (Telegram)."""
    if auth_status == AuthenticityStatus.AUTHENTIC.value:
        result["authenticity"] = "Original"
    elif auth_status == AuthenticityStatus.FAKE.value:
        result["authenticity"] = "Fake"
    else:
        result["authenticity"] = "Suspicious"
    result["probability"] = float(score)
    result["model_used"] = result.get("parser_used") or "pdf_pipeline"


def _ensure_min_verdicts_for_non_authentic(verdicts: list[Any], auth_status: str) -> list[str]:
    normalized = [str(v).strip() for v in verdicts if str(v).strip()]
    if normalized:
        return normalized
    if auth_status == AuthenticityStatus.FAKE.value:
        return [VerdictCode.FAKE_PROOF.value]
    if auth_status == AuthenticityStatus.SUSPICIOUS.value:
        return [VerdictCode.ML_HIGH_FAKE_RISK.value]
    return normalized


def save_telegram_processing_as_document(result: Dict[str, Any]) -> Optional[str]:
    """
    Insert a completed Document for a Telegram-processed PDF.

    Expects result keys: file_path, db_user_id, company_id, fields, metadata, features, verdicts.
    Returns document_id or None.
    """
    file_path = result.get("file_path")
    db_user_id = result.get("db_user_id")
    company_id = result.get("company_id")
    if not file_path or db_user_id is None or company_id is None:
        logger.error("save_telegram_processing_as_document: missing file_path, db_user_id or company_id")
        return None
    if not os.path.isfile(file_path):
        logger.error("save_telegram_processing_as_document: file missing: %s", file_path)
        return None

    fields = result.get("fields") or {}
    metadata = result.get("metadata") or {}
    features = result.get("features") or {}
    verdicts: List[Any] = result.get("verdicts") or []
    if isinstance(verdicts, dict):
        verdicts = list(verdicts.values()) if verdicts else []

    auth_status, auth_score = _verdicts_to_authenticity(verdicts, metadata, fields)
    verdicts = _ensure_min_verdicts_for_non_authentic(verdicts, auth_status)
    _enrich_result_for_notify(result, auth_status, auth_score)

    path_obj = Path(file_path)
    original_name = path_obj.name
    try:
        file_size = path_obj.stat().st_size
    except OSError:
        file_size = 0

    document_id = f"doc_{secrets.token_urlsafe(16)}"
    fhash = _sha256_file(file_path)

    extracted_amount = None
    if isinstance(fields, dict):
        raw_amt = fields.get("amount") or fields.get("sum")
        if raw_amt is None and isinstance(result, dict):
            raw_amt = result.get("amount")
        if raw_amt is None and isinstance(features, dict):
            raw_amt = features.get("amount")
        if raw_amt is not None:
            try:
                extracted_amount = Decimal(str(raw_amt).replace(",", ".").replace(" ", ""))
            except Exception:
                extracted_amount = None

    session = SessionLocal()
    try:
        doc = Document(
            document_id=document_id,
            user_id=int(db_user_id),
            company_id=int(company_id),
            filename=original_name,
            original_filename=original_name,
            file_path=str(path_obj.resolve()),
            file_size=file_size,
            file_hash=fhash,
            mime_type="application/pdf",
            status=ProcessingStatus.COMPLETED.value,
            authenticity_status=auth_status,
            authenticity_score=auth_score,
            authenticity_confidence=auth_score,
            authenticity_details={"verdicts": verdicts, "parser": result.get("parser_used")},
            extracted_amount=extracted_amount,
            extracted_bank=(fields.get("bank") if isinstance(fields, dict) else None)
            or (metadata.get("bank") if isinstance(metadata, dict) else None),
            metadata_analysis=metadata if metadata else None,
            extracted_data=fields if fields else None,
            visual_analysis=features if features else None,
            upload_source="telegram",
        )
        session.add(doc)
        session.commit()
        logger.info("Telegram flow: saved Document %s for user %s", document_id, db_user_id)
        return document_id
    except Exception as e:
        logger.exception("save_telegram_processing_as_document failed: %s", e)
        session.rollback()
        return None
    finally:
        session.close()
