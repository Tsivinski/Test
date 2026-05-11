"""
Совместимость legacy Telegram-бота и ML-модулей с текущей SQLAlchemy-схемой (users/companies/documents).

Часть функций — заглушки (обучение/active learning без таблицы checks).
Админ-команды бота с сырым SQL к таблице checks могут не работать на SQLite без этой таблицы.
"""

from __future__ import annotations

import json
import logging
import sqlite3
from typing import Any, Dict, List, Optional

from sqlalchemy import func

from src.db.database import SessionLocal, engine
from src.db.init_schema import init_schema
from src.models.company import Company
from src.models.document import Document
from src.models.enums import AuthenticityStatus
from src.models.user import User

logger = logging.getLogger(__name__)

_check_stub_seq = 0

# --- ML / adaptive learning (нет таблицы predictions → заглушки) ---


def get_recent_corrections(limit: int = 50) -> list:
    return []


def get_uncertain_predictions(confidence_threshold: float = 0.5, limit: int = 50) -> list:
    return []


def log_correction_event(*args: Any, **kwargs: Any) -> None:
    pass


def mark_prediction_corrected(*args: Any, **kwargs: Any) -> None:
    pass


def get_labeled_checks_count() -> int:
    return 0


def get_recent_labeled_checks(limit: int = 100) -> list:
    return []


def get_recent_performance_metrics(**kwargs: Any) -> dict:
    return {}


def log_performance_metrics(*args: Any, **kwargs: Any) -> None:
    pass


def log_retraining_event(*args: Any, **kwargs: Any) -> None:
    pass


# --- init ---


def init_db() -> None:
    init_schema()


def get_placeholder() -> str:
    return "?" if engine.dialect.name == "sqlite" else "%s"


def get_conn() -> sqlite3.Connection:
    """Сырой SQLite для legacy admin-команд (ожидают таблицу checks)."""
    url = str(engine.url)
    if not url.startswith("sqlite:///"):
        raise RuntimeError(
            "get_conn: поддержан только sqlite; для Postgres админ-команды бота нужно переписать."
        )
    path = url.replace("sqlite:///", "", 1)
    return sqlite3.connect(path)


# --- Пользователи / компании ---


def _user_dict(u: Optional[User]) -> Optional[dict]:
    if u is None:
        return None
    d = {c.name: getattr(u, c.name) for c in u.__table__.columns}
    d["is_company_admin"] = 1 if getattr(u, "role", None) == "admin" else 0
    return d


def _company_dict(c: Optional[Company]) -> Optional[dict]:
    if c is None:
        return None
    s = c.settings if isinstance(c.settings, dict) else {}
    return {
        "id": c.id,
        "rowid": c.id,
        "name": c.name,
        "csv_file_path": s.get("csv_file_path"),
        "pdf_folder_path": s.get("pdf_folder_path"),
        "password_hash": s.get("company_password_hash") or s.get("password_hash"),
        "created_at": c.created_at.isoformat() if c.created_at else None,
    }


def get_user_by_telegram(telegram_id: int) -> Optional[dict]:
    db = SessionLocal()
    try:
        u = db.query(User).filter(User.telegram_id == telegram_id).first()
        return _user_dict(u)
    finally:
        db.close()


def get_company_by_id(company_id: int) -> Optional[dict]:
    db = SessionLocal()
    try:
        c = db.query(Company).filter(Company.id == company_id).first()
        return _company_dict(c)
    finally:
        db.close()


def get_company_by_name(name: str) -> Optional[dict]:
    db = SessionLocal()
    try:
        c = db.query(Company).filter(Company.name == name).first()
        return _company_dict(c)
    finally:
        db.close()


def create_company(
    name: str,
    password_hash: str,
    csv_file_path: Optional[str] = None,
    pdf_folder_path: Optional[str] = None,
) -> int:
    db = SessionLocal()
    try:
        settings = {
            "csv_file_path": csv_file_path,
            "pdf_folder_path": pdf_folder_path,
            "company_password_hash": password_hash,
        }
        c = Company(name=name, settings=settings, is_active=True)
        db.add(c)
        db.commit()
        db.refresh(c)
        return c.id
    finally:
        db.close()


def add_user(
    telegram_id: int, first_name: str, last_name: str, company_id: int
) -> dict:
    db = SessionLocal()
    try:
        u = db.query(User).filter(User.telegram_id == telegram_id).first()
        if u:
            u.first_name = first_name
            u.last_name = last_name
            u.company_id = company_id
            db.commit()
            db.refresh(u)
            return _user_dict(u)
        u = User(
            telegram_id=telegram_id,
            first_name=first_name,
            last_name=last_name,
            company_id=company_id,
            role="user",
            is_active=True,
        )
        db.add(u)
        db.commit()
        db.refresh(u)
        return _user_dict(u)
    finally:
        db.close()


def get_company_admin(company_id: int) -> Optional[dict]:
    db = SessionLocal()
    try:
        u = (
            db.query(User)
            .filter(User.company_id == company_id, User.role == "admin")
            .first()
        )
        return _user_dict(u)
    finally:
        db.close()


def set_company_admin(user_id: int, is_admin: bool = True) -> None:
    db = SessionLocal()
    try:
        u = db.query(User).filter(User.id == user_id).first()
        if u:
            u.role = "admin" if is_admin else "user"
            db.commit()
    finally:
        db.close()


def update_user_company(telegram_id: int, company_id: int) -> None:
    db = SessionLocal()
    try:
        u = db.query(User).filter(User.telegram_id == telegram_id).first()
        if u:
            u.company_id = company_id
            db.commit()
    finally:
        db.close()


def update_notification_settings(telegram_id: int, enabled: bool) -> None:
    db = SessionLocal()
    try:
        u = db.query(User).filter(User.telegram_id == telegram_id).first()
        if not u:
            return
        ns = dict(u.notification_settings or {})
        ns["telegram_notifications"] = enabled
        u.notification_settings = ns
        db.commit()
    finally:
        db.close()


def get_user_checks(telegram_id: int, company_id: int) -> List[dict]:
    """Первый аргумент — Telegram ID (как в handle_document)."""
    db = SessionLocal()
    try:
        u = (
            db.query(User)
            .filter(User.telegram_id == telegram_id, User.company_id == company_id)
            .first()
        )
        if not u:
            return []
        docs = (
            db.query(Document)
            .filter(Document.user_id == u.id)
            .order_by(Document.created_at.desc())
            .limit(200)
            .all()
        )
        out = []
        for d in docs:
            row = d.__dict__.copy()
            row.pop("_sa_instance_state", None)
            out.append(row)
        return out
    finally:
        db.close()


def _document_compat_fields(row: dict) -> dict:
    """Поля в стиле legacy checks для команд бота (my_checks и т.д.)."""
    auth_en = row.get("authenticity_status") or ""
    ru_map = {
        AuthenticityStatus.AUTHENTIC.value: "Оригинальный",
        "authentic": "Оригинальный",
        AuthenticityStatus.SUSPICIOUS.value: "Подозрительный",
        "suspicious": "Подозрительный",
        AuthenticityStatus.FAKE.value: "Поддельный",
        "fake": "Поддельный",
        AuthenticityStatus.UNKNOWN.value: "Неизвестно",
    }
    row["authenticity"] = ru_map.get(auth_en, auth_en or "Неизвестно")
    row["issuer_bank"] = row.get("extracted_bank") or ""
    row["filename"] = row.get("original_filename") or row.get("filename") or "файл"
    ed = row.get("extracted_date")
    row["date_str"] = ed.isoformat() if ed else None
    amt = row.get("extracted_amount")
    if amt is not None:
        row["features_json"] = json.dumps({"amount": str(amt)})
    return row


def get_company_checks(company_id: int, limit: int = 50) -> List[dict]:
    db = SessionLocal()
    try:
        docs = (
            db.query(Document)
            .filter(Document.company_id == company_id)
            .order_by(Document.created_at.desc())
            .limit(limit)
            .all()
        )
        out = []
        for d in docs:
            row = d.__dict__.copy()
            row.pop("_sa_instance_state", None)
            out.append(_document_compat_fields(row))
        return out
    finally:
        db.close()


def get_user_checks_compat(telegram_id: int, limit: int = 50) -> List[dict]:
    """Документы пользователя в формате legacy-бота (как список /api/v1/documents для этого user_id)."""
    db = SessionLocal()
    try:
        u = db.query(User).filter(User.telegram_id == telegram_id).first()
        if not u:
            return []
        docs = (
            db.query(Document)
            .filter(Document.user_id == u.id)
            .order_by(Document.created_at.desc())
            .limit(limit)
            .all()
        )
        out = []
        for d in docs:
            row = d.__dict__.copy()
            row.pop("_sa_instance_state", None)
            out.append(_document_compat_fields(row))
        return out
    finally:
        db.close()


def get_company_statistics(company_id: int) -> dict:
    db = SessionLocal()
    try:
        auth = AuthenticityStatus
        total = (
            db.query(func.count(Document.id))
            .filter(Document.company_id == company_id)
            .scalar()
            or 0
        )
        originals = (
            db.query(func.count(Document.id))
            .filter(
                Document.company_id == company_id,
                Document.authenticity_status == auth.AUTHENTIC.value,
            )
            .scalar()
            or 0
        )
        fakes = (
            db.query(func.count(Document.id))
            .filter(
                Document.company_id == company_id,
                Document.authenticity_status == auth.FAKE.value,
            )
            .scalar()
            or 0
        )
        suspicious = (
            db.query(func.count(Document.id))
            .filter(
                Document.company_id == company_id,
                Document.authenticity_status == auth.SUSPICIOUS.value,
            )
            .scalar()
            or 0
        )
        unlabeled = (
            db.query(func.count(Document.id))
            .filter(
                Document.company_id == company_id,
                Document.authenticity_status.is_(None),
            )
            .scalar()
            or 0
        )
        banks_rows = (
            db.query(Document.extracted_bank, func.count(Document.id))
            .filter(
                Document.company_id == company_id,
                Document.extracted_bank.isnot(None),
                Document.extracted_bank != "",
            )
            .group_by(Document.extracted_bank)
            .all()
        )
        banks = {str(b[0]): int(b[1]) for b in banks_rows if b[0]}
        last = (
            db.query(Document.created_at)
            .filter(Document.company_id == company_id)
            .order_by(Document.created_at.desc())
            .limit(1)
            .scalar()
        )
        last_check_date = last.isoformat() if last else None
        n = int(total)
        return {
            "total": n,
            "total_checks": n,
            "total_documents": n,
            "originals": int(originals),
            "fakes": int(fakes),
            "suspicious": int(suspicious),
            "unlabeled": int(unlabeled),
            "banks": banks,
            "last_check_date": last_check_date,
        }
    finally:
        db.close()


def get_all_companies() -> List[dict]:
    db = SessionLocal()
    try:
        companies = db.query(Company).order_by(Company.name).all()
        out = []
        for c in companies:
            cnt = (
                db.query(func.count(Document.id))
                .filter(Document.company_id == c.id)
                .scalar()
            )
            out.append(
                {
                    "id": c.id,
                    "name": c.name,
                    "document_count": int(cnt or 0),
                    "check_count": int(cnt or 0),
                }
            )
        return out
    finally:
        db.close()


def get_active_model_version() -> str:
    return "Не обучена"


def get_model_weights() -> Dict[str, float]:
    """Пустой dict — ensemble берёт default_weights."""
    return {}


def update_model_weights(weights: Dict[str, float]) -> None:
    logger.debug("update_model_weights (no-op): %s", weights)


def save_model_version(version: str, feature_keys_hash: str) -> None:
    logger.info(
        "save_model_version stub version=%s feature_hash=%s",
        version,
        feature_keys_hash,
    )


def get_db_connection() -> sqlite3.Connection:
    return get_conn()


def get_stats_optimized() -> Dict[str, Any]:
    db = SessionLocal()
    try:
        total = db.query(func.count(Document.id)).scalar() or 0
        auth = AuthenticityStatus
        originals = (
            db.query(func.count(Document.id))
            .filter(Document.authenticity_status == auth.AUTHENTIC.value)
            .scalar()
            or 0
        )
        fakes = (
            db.query(func.count(Document.id))
            .filter(Document.authenticity_status == auth.FAKE.value)
            .scalar()
            or 0
        )
        suspicious = (
            db.query(func.count(Document.id))
            .filter(Document.authenticity_status == auth.SUSPICIOUS.value)
            .scalar()
            or 0
        )
        unlabeled = (
            db.query(func.count(Document.id))
            .filter(Document.authenticity_status.is_(None))
            .scalar()
            or 0
        )
        banks_rows = (
            db.query(Document.extracted_bank, func.count(Document.id))
            .filter(
                Document.extracted_bank.isnot(None),
                Document.extracted_bank != "",
            )
            .group_by(Document.extracted_bank)
            .all()
        )
        banks = {str(b[0]): int(b[1]) for b in banks_rows if b[0]}
        return {
            "total": int(total),
            "originals": int(originals),
            "fakes": int(fakes),
            "suspicious": int(suspicious),
            "unlabeled": int(unlabeled),
            "banks": banks,
            "model_version": get_active_model_version(),
        }
    finally:
        db.close()


def get_checks_optimized(
    page: int = 1, page_size: int = 10, filters: Optional[Dict[str, Any]] = None
) -> Dict[str, Any]:
    """Совместимость с legacy API checks: данные из documents + join."""
    filters = filters or {}
    db = SessionLocal()
    try:
        q = (
            db.query(Document, Company.name, User.first_name, User.last_name)
            .join(Company, Document.company_id == Company.id)
            .join(User, Document.user_id == User.id)
        )
        if filters.get("id"):
            q = q.filter(Document.id == filters["id"])
        if filters.get("company_id"):
            q = q.filter(Document.company_id == int(filters["company_id"]))
        if filters.get("bank"):
            q = q.filter(Document.extracted_bank == filters["bank"])

        total = q.count()
        offset = (page - 1) * page_size
        rows = (
            q.order_by(Document.created_at.desc())
            .offset(offset)
            .limit(page_size)
            .all()
        )
        data = []
        for doc, co_name, fn, ln in rows:
            meta = doc.metadata_analysis or doc.extraction_summary or {}
            if not isinstance(meta, dict):
                meta = {}
            data.append(
                {
                    "id": doc.id,
                    "metadata_json": json.dumps(meta, ensure_ascii=False)
                    if meta
                    else None,
                    "company_name": co_name,
                    "first_name": fn,
                    "last_name": ln,
                    "issuer_bank": doc.extracted_bank or "",
                    "created_at": doc.created_at.isoformat()
                    if doc.created_at
                    else None,
                    "label": None,
                    "company_id": doc.company_id,
                    "user_id": doc.user_id,
                    "filename": doc.original_filename,
                    "status_operation": doc.extracted_payment_status,
                }
            )
        ps = page_size or 1
        total_pages = (total + ps - 1) // ps
        return {
            "data": data,
            "page": page,
            "page_size": page_size,
            "total": total,
            "total_pages": total_pages,
        }
    finally:
        db.close()


# --- checks / обучение (legacy) ---


def save_check(
    company_id: int,
    user_id: int,
    filename: str,
    file_path: str,
    issuer_bank: str,
    status_operation: str,
    date_str: str,
    time_str: str,
    authenticity: str,
    probability: float,
    verdicts: Any,
    metadata: dict,
    features: dict,
    operation_dt: Optional[str] = None,
) -> int:
    global _check_stub_seq
    _check_stub_seq += 1
    if isinstance(verdicts, list):
        verdicts = json.dumps(verdicts, ensure_ascii=False)
    logger.debug(
        "save_check stub id=%s company=%s user=%s file=%s",
        _check_stub_seq,
        company_id,
        user_id,
        filename,
    )
    return _check_stub_seq


def log_prediction(**kwargs: Any) -> None:
    pass


def set_check_label(check_id: int, label: int) -> None:
    pass


def get_all_labeled() -> list:
    return []
