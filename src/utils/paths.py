"""Утилиты для работы с путями"""
from pathlib import Path
from src.config import DATA_DIR, UPLOADS_DIR, MODEL_DIR, DATABASE_DIR

def get_uploads_path(filename: str = "") -> Path:
    """Получить путь к файлу в uploads/"""
    uploads = Path(UPLOADS_DIR)
    uploads.mkdir(parents=True, exist_ok=True)
    return uploads / filename if filename else uploads

def get_models_path(filename: str = "") -> Path:
    """Получить путь к файлу в models/"""
    # MODEL_DIR уже Path объект из config.py
    if isinstance(MODEL_DIR, Path):
        models = MODEL_DIR
    else:
        models = Path(MODEL_DIR)
    models.mkdir(parents=True, exist_ok=True)
    return models / filename if filename else models

def get_database_path(filename: str = "checks.db") -> Path:
    """Получить путь к файлу БД"""
    return DATABASE_DIR / filename

def get_backups_path(filename: str = "") -> Path:
    """Получить путь к файлу в backups/"""
    from src.config import BACKUPS_DIR
    backups = Path(BACKUPS_DIR)
    backups.mkdir(parents=True, exist_ok=True)
    return backups / filename if filename else backups

