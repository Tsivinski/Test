#!/usr/bin/env python3
"""
Локальная система хранения вместо Google Drive/Sheets
"""

import csv
import json
import os
from datetime import datetime
from pathlib import Path


def create_company_resources_local(company_name):
    """Создает локальные ресурсы для компании"""
    print(f"🏢 Создание локальных ресурсов для '{company_name}'")

    # Создаем папку для компании
    company_dir = Path(f"companies/{company_name}")
    company_dir.mkdir(parents=True, exist_ok=True)

    # Создаем CSV файл для данных
    csv_file = company_dir / "checks.csv"

    # Заголовки CSV файла
    headers = [
        "ID",
        "Filename",
        "Bank",
        "Amount",
        "Date",
        "Time",
        "Status",
        "Authenticity",
        "Probability",
        "Label",
        "Created_At",
        "Drive_Link",
    ]

    # Создаем CSV файл с заголовками, если его нет
    if not csv_file.exists():
        with open(csv_file, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(headers)
        print(f"✅ CSV файл создан: {csv_file}")

    # Создаем папку для PDF файлов
    pdf_dir = company_dir / "pdf_files"
    pdf_dir.mkdir(exist_ok=True)
    print(f"✅ Папка для PDF создана: {pdf_dir}")

    # Возвращаем пути к локальным ресурсам
    return str(csv_file), str(pdf_dir)


def append_row_to_local_csv(csv_file, row_data):
    """Добавляет строку в локальный CSV файл"""
    try:
        with open(csv_file, "a", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(row_data)
        print(f"✅ Данные добавлены в {csv_file}")
        return True
    except Exception as e:
        print(f"❌ Ошибка записи в CSV: {e}")
        return False


def save_pdf_locally(pdf_path, company_pdf_dir):
    """Сохраняет PDF файл локально"""
    try:
        import shutil

        filename = os.path.basename(pdf_path)
        local_path = os.path.join(company_pdf_dir, filename)
        shutil.copy2(pdf_path, local_path)
        print(f"✅ PDF сохранен: {local_path}")
        return local_path
    except Exception as e:
        print(f"❌ Ошибка сохранения PDF: {e}")
        return None


def get_company_stats(company_name):
    """Получает статистику компании"""
    csv_file = Path(f"companies/{company_name}/checks.csv")

    if not csv_file.exists():
        return {"total": 0, "originals": 0, "suspicious": 0}

    try:
        with open(csv_file, "r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            rows = list(reader)

        total = len(rows)
        originals = sum(1 for row in rows if row.get("Label") == "Original")
        suspicious = sum(1 for row in rows if row.get("Label") == "Suspicious")

        return {"total": total, "originals": originals, "suspicious": suspicious}
    except Exception as e:
        print(f"❌ Ошибка чтения статистики: {e}")
        return {"total": 0, "originals": 0, "suspicious": 0}


if __name__ == "__main__":
    # Тестирование
    result = create_company_resources_local("Test Company")
    print(f"Результат: {result}")
