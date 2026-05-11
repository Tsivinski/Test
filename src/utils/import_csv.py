# import_csv.py
import csv
import json
import sqlite3
from pathlib import Path

from src.config import DB_FILE

CSV_PATH = Path("features.csv")
DB = DB_FILE


def import_csv_to_db():
    conn = sqlite3.connect(DB)
    cur = conn.cursor()
    # проверка/создание таблицы (если DB пустая)
    cur.execute(
        """
    CREATE TABLE IF NOT EXISTS checks (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        company_id INTEGER,
        user_id INTEGER,
        filename TEXT,
        file_path TEXT,
        issuer_bank TEXT,
        status_operation TEXT,
        date_str TEXT,
        time_str TEXT,
        authenticity TEXT,
        probability REAL,
        verdicts TEXT,
        metadata_json TEXT,
        features_json TEXT,
        label INTEGER,
        created_at TEXT
    )
    """
    )
    if not CSV_PATH.exists():
        print("features.csv не найден. Положи файл в корень проекта.")
        return
    with open(CSV_PATH, newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for row in reader:
            filename = row.get("file") or row.get("filename")
            issuer_bank = row.get("issuer_bank") or ""
            bank_found = row.get("bank_found") or ""
            amount = row.get("amount") or ""
            date = row.get("date") or row.get("date_str") or ""
            time = row.get("time") or row.get("time_str") or ""
            status = row.get("status_operation") or row.get("status") or ""
            pdf_created = row.get("pdf_created") or ""
            pdf_modified = row.get("pdf_modified") or ""
            pdf_producer = row.get("pdf_producer") or ""
            # сохраняем часть данных в metadata_json & features_json empty
            metadata = {
                "created": pdf_created,
                "modified": pdf_modified,
                "producer": pdf_producer,
            }
            features = {
                "has_issuer": 1 if issuer_bank else 0,
                "has_amount": 1 if amount else 0,
            }
            cur.execute(
                """
            INSERT INTO checks (filename, issuer_bank, status_operation, date_str, time_str, metadata_json, features_json)
            VALUES (?,?,?,?,?,?,?)
            """,
                (
                    filename,
                    issuer_bank,
                    status,
                    date,
                    time,
                    json.dumps(metadata, ensure_ascii=False),
                    json.dumps(features),
                ),
            )
    conn.commit()
    conn.close()
    print("Импорт завершён.")


if __name__ == "__main__":
    import_csv_to_db()
