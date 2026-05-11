# db_orm.py - SQLAlchemy ORM database operations
import json
from datetime import datetime

import bcrypt
from sqlalchemy.orm import Session

from models import Check, Company, ModelVersion, User, get_db


def create_company(
    name: str, password: str, csv_file_path: str = None, pdf_folder_path: str = None
) -> int:
    """Create a new company"""
    db = next(get_db())
    try:
        password_hash = bcrypt.hashpw(
            password.encode("utf-8"), bcrypt.gensalt()
        ).decode("utf-8")
        company = Company(
            name=name,
            password_hash=password_hash,
            csv_file_path=csv_file_path,
            pdf_folder_path=pdf_folder_path,
        )
        db.add(company)
        db.commit()
        return company.id
    finally:
        db.close()


def get_company_by_name(name: str) -> dict:
    """Get company by name"""
    db = next(get_db())
    try:
        company = db.query(Company).filter(Company.name == name).first()
        return company.__dict__ if company else None
    finally:
        db.close()


def get_company_by_id(company_id: int) -> dict:
    """Get company by ID"""
    db = next(get_db())
    try:
        company = db.query(Company).filter(Company.id == company_id).first()
        return company.__dict__ if company else None
    finally:
        db.close()


def add_user(
    telegram_id: int, first_name: str, last_name: str, company_id: int
) -> dict:
    """Add or get user"""
    db = next(get_db())
    try:
        user = db.query(User).filter(User.telegram_id == telegram_id).first()
        if not user:
            user = User(
                telegram_id=telegram_id,
                first_name=first_name,
                last_name=last_name,
                company_id=company_id,
            )
            db.add(user)
            db.commit()
        return user.__dict__
    finally:
        db.close()


def get_user_by_telegram(telegram_id: int) -> dict:
    """Get user by telegram ID"""
    db = next(get_db())
    try:
        user = db.query(User).filter(User.telegram_id == telegram_id).first()
        return user.__dict__ if user else None
    finally:
        db.close()


def save_check(
    company_id: int,
    user_id: int,
    filename: str,
    drive_link: str,
    issuer_bank: str,
    status_operation: str,
    date_str: str,
    time_str: str,
    authenticity: str,
    probability: float,
    verdicts: str,
    metadata: dict,
    features: dict,
    operation_dt: str = None,
) -> int:
    """Save check to database"""
    db = next(get_db())
    try:
        # Parse operation_dt if provided
        operation_dt_parsed = None
        if operation_dt:
            try:
                operation_dt_parsed = datetime.fromisoformat(operation_dt)
            except:
                pass

        check = Check(
            company_id=company_id,
            user_id=user_id,
            filename=filename,
            drive_link=drive_link,
            issuer_bank=issuer_bank,
            status_operation=status_operation,
            date_str=date_str,
            time_str=time_str,
            operation_dt=operation_dt_parsed,
            authenticity=authenticity,
            probability=probability,
            verdicts=verdicts,
            metadata_json=json.dumps(metadata, ensure_ascii=False),
            features_json=json.dumps(features, ensure_ascii=False),
        )
        db.add(check)
        db.commit()
        return check.id
    finally:
        db.close()


def set_check_label(check_id: int, label: int):
    """Set check label"""
    db = next(get_db())
    try:
        check = db.query(Check).filter(Check.id == check_id).first()
        if check:
            check.label = label
            db.commit()
    finally:
        db.close()


def get_all_labeled():
    """Get all labeled checks for training"""
    db = next(get_db())
    try:
        checks = db.query(Check).filter(Check.label.isnot(None)).all()
        return [(c.id, c.features_json, c.label) for c in checks]
    finally:
        db.close()


def list_recent_checks(limit: int = 100):
    """List recent checks"""
    db = next(get_db())
    try:
        checks = db.query(Check).order_by(Check.id.desc()).limit(limit).all()
        return [c.__dict__ for c in checks]
    finally:
        db.close()


def enqueue_gapi(op: str, payload: dict) -> int:
    """Enqueue Google API operation"""
    db = next(get_db())
    try:
        queue_item = GapiQueue(
            op=op, payload_json=json.dumps(payload, ensure_ascii=False)
        )
        db.add(queue_item)
        db.commit()
        return queue_item.id
    finally:
        db.close()


def fetch_gapi_batch(limit: int = 20):
    """Fetch GAPI queue batch"""
    db = next(get_db())
    try:
        items = db.query(GapiQueue).order_by(GapiQueue.id.asc()).limit(limit).all()
        result = []
        for item in items:
            data = item.__dict__.copy()
            try:
                data["payload"] = json.loads(item.payload_json or "{}")
            except:
                data["payload"] = {}
            result.append(data)
        return result
    finally:
        db.close()


def mark_gapi_success(qid: int):
    """Mark GAPI operation as successful"""
    db = next(get_db())
    try:
        db.query(GapiQueue).filter(GapiQueue.id == qid).delete()
        db.commit()
    finally:
        db.close()


def mark_gapi_failure(qid: int, error: str):
    """Mark GAPI operation as failed"""
    db = next(get_db())
    try:
        item = db.query(GapiQueue).filter(GapiQueue.id == qid).first()
        if item:
            item.attempts = (item.attempts or 0) + 1
            item.last_error = error[:500]
            item.updated_at = datetime.utcnow()
            db.commit()
    finally:
        db.close()


def save_model_version(version: str, feature_keys_hash: str):
    """Save model version"""
    db = next(get_db())
    try:
        # Deactivate old versions
        db.query(ModelVersion).update({ModelVersion.is_active: False})

        # Add new version
        model_version = ModelVersion(
            version=version, feature_keys_hash=feature_keys_hash, is_active=True
        )
        db.add(model_version)
        db.commit()
    finally:
        db.close()


def get_active_model_version():
    """Get active model version"""
    db = next(get_db())
    try:
        version = db.query(ModelVersion).filter(ModelVersion.is_active == True).first()
        return version.__dict__ if version else None
    finally:
        db.close()
