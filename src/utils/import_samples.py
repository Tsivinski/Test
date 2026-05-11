# import_samples.py — отладочный, безопасный импорт PDF -> БД
import json
import os
import sqlite3
import traceback
from datetime import datetime
from pathlib import Path

# импорт парсера
from src.parsers.advanced_parser import extract_features_and_verdicts

from src.config import DB_FILE
from src.db import init_db

UPLOADS_DIR = Path("uploads")
DB_PATH = Path(DB_FILE)
os.makedirs(UPLOADS_DIR, exist_ok=True)
os.makedirs(DB_PATH.parent, exist_ok=True)


def init_db_if_needed():
    """Вызываем общую инициализацию схемы БД из модуля db."""
    init_db()


def safe_insert(conn, row):
    """Вставляем только проверенные поля (и сериализуем JSON-поля)"""
    cur = conn.cursor()
    cur.execute(
        """
        INSERT INTO checks
        (filename, issuer_bank, status_operation, date_str, time_str,
         verdicts, metadata_json, features_json, label, created_at, operation_dt)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """,
        (
            row.get("filename"),
            row.get("issuer_bank"),
            row.get("status_operation") or row.get("status") or None,
            row.get("date_str") or row.get("operation_date") or row.get("date"),
            row.get("time_str") or row.get("operation_time") or row.get("time"),
            # row.get("pdf_producer") or (row.get("metadata") and row["metadata"].get("producer")) or row.get("producer"),  # Удалено
            # verdicts may be list or string
            (
                "; ".join(row["verdicts"])
                if isinstance(row.get("verdicts"), (list, tuple))
                else row.get("verdicts")
            ),
            json.dumps(row.get("metadata") or row.get("metadata_json") or {}),
            json.dumps(row.get("features") or row.get("features_json") or {}),
            row.get("label"),
            row.get("created_at") or datetime.utcnow().isoformat(),
            row.get("operation_dt"),
        ),
    )
    conn.commit()


def import_all():
    init_db_if_needed()
    conn = sqlite3.connect(DB_PATH)
    files = sorted([p for p in UPLOADS_DIR.iterdir() if p.suffix.lower() == ".pdf"])
    if not files:
        print("[WARN] Папка uploads/ пуста")
    for p in files:
        print(f"[INFO] Обработка {p}")
        try:
            fields, metadata, features, verdicts = extract_features_and_verdicts(str(p))
            # Покажем, что вернул парсер (для отладки)
            print("  extracted fields:", list(fields.keys()))
            # Небольшая защита: убедимся, что issuer/amount/date хоть как-то есть
            # Собираем строку для вставки
            row = {
                "filename": p.name,
                "issuer_bank": fields.get("issuer_bank"),
                "status_operation": fields.get("status_operation"),
                "date_str": fields.get("date_str"),
                "time_str": fields.get("time_str"),
                "pdf_producer": metadata.get("producer"),
                "verdicts": "; ".join(verdicts) if verdicts else None,
                "metadata": json.dumps(metadata),
                "features": json.dumps(features),
                "label": None,
                "created_at": datetime.utcnow().isoformat(),
            }
            safe_insert(conn, row)
            print(f"  [OK] Добавлен {p.name}")
        except Exception as e:
            # распечатаем подробный traceback
            print(f"[ERROR] Не удалось обработать {p.name}: {e}")
            traceback.print_exc()
    conn.close()
    print("[DONE] Все файлы обработаны (или попытались быть обработанными).")


if __name__ == "__main__":
    import_all()
