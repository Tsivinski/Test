#!/usr/bin/env python3
"""
Система хранения данных в CSV файлах вместо Google Sheets
"""

import csv
import json
import os
import shutil
from datetime import datetime
from pathlib import Path


class CSVStorageSystem:
    """Система хранения данных в CSV файлах"""

    def __init__(self, base_dir="companies"):
        self.base_dir = Path(base_dir)
        self.base_dir.mkdir(exist_ok=True)

        # Заголовки CSV файла
        self.headers = [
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
            "File_Path",
            "Drive_Link",
        ]

    def create_company_resources(self, company_name):
        """Создает ресурсы для компании"""
        print(f"🏢 Создание ресурсов для компании: {company_name}")

        # Создаем папку компании
        company_dir = self.base_dir / company_name
        company_dir.mkdir(exist_ok=True)

        # Создаем CSV файл
        csv_file = company_dir / "checks.csv"
        if not csv_file.exists():
            with open(csv_file, "w", newline="", encoding="utf-8") as f:
                writer = csv.writer(f)
                writer.writerow(self.headers)
            print(f"✅ CSV файл создан: {csv_file}")

        # Создаем папку для PDF файлов
        pdf_dir = company_dir / "pdf_files"
        pdf_dir.mkdir(exist_ok=True)
        print(f"✅ Папка для PDF создана: {pdf_dir}")

        return str(csv_file), str(pdf_dir)

    def append_row_to_csv(self, csv_file, row_data):
        """Добавляет строку в CSV файл"""
        try:
            with open(csv_file, "a", newline="", encoding="utf-8") as f:
                writer = csv.writer(f)
                writer.writerow(row_data)
            print(f"✅ Данные добавлены в {csv_file}")
            return True
        except Exception as e:
            print(f"❌ Ошибка записи в CSV: {e}")
            return False

    def save_pdf_file(self, pdf_path, company_pdf_dir):
        """Сохраняет PDF файл локально"""
        try:
            filename = os.path.basename(pdf_path)
            local_path = os.path.join(company_pdf_dir, filename)
            shutil.copy2(pdf_path, local_path)
            print(f"✅ PDF сохранен: {local_path}")
            return local_path
        except Exception as e:
            print(f"❌ Ошибка сохранения PDF: {e}")
            return None

    def get_company_stats(self, company_name):
        """Получает статистику компании"""
        csv_file = self.base_dir / company_name / "checks.csv"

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

    def get_company_checks(self, company_name, page=1, page_size=50):
        """Получает список чеков компании"""
        csv_file = self.base_dir / company_name / "checks.csv"

        if not csv_file.exists():
            return []

        try:
            with open(csv_file, "r", encoding="utf-8") as f:
                reader = csv.DictReader(f)
                rows = list(reader)

            # Пагинация
            start = (page - 1) * page_size
            end = start + page_size
            return rows[start:end]

        except Exception as e:
            print(f"❌ Ошибка чтения чеков: {e}")
            return []

    def export_to_excel(self, company_name):
        """Экспортирует данные в Excel файл"""
        try:
            import pandas as pd

            csv_file = self.base_dir / company_name / "checks.csv"
            excel_file = self.base_dir / company_name / f"{company_name}_checks.xlsx"

            # Читаем CSV
            df = pd.read_csv(csv_file)

            # Сохраняем в Excel
            df.to_excel(excel_file, index=False)
            print(f"✅ Excel файл создан: {excel_file}")
            return str(excel_file)

        except ImportError:
            print("❌ Библиотека pandas не установлена")
            return None
        except Exception as e:
            print(f"❌ Ошибка экспорта в Excel: {e}")
            return None


def test_csv_system():
    """Тестирование системы CSV"""
    print("🧪 ТЕСТИРОВАНИЕ CSV СИСТЕМЫ")
    print("=" * 50)

    # Создаем систему
    csv_system = CSVStorageSystem()

    # Создаем ресурсы для тестовой компании
    csv_file, pdf_dir = csv_system.create_company_resources("Test Company CSV")

    # Добавляем тестовые данные
    test_data = [
        "1",
        "test_check.pdf",
        "Сбербанк",
        "1000.00",
        "2025-10-18",
        "13:00:00",
        "Выполнен",
        "Original",
        "0.95",
        "Original",
        "2025-10-18 13:00:00",
        "file://test.pdf",
        "https://example.com",
    ]

    csv_system.append_row_to_csv(csv_file, test_data)

    # Получаем статистику
    stats = csv_system.get_company_stats("Test Company CSV")
    print(f"📊 Статистика: {stats}")

    # Получаем чеки
    checks = csv_system.get_company_checks("Test Company CSV")
    print(f"📋 Чеков: {len(checks)}")

    print("✅ CSV система работает!")


if __name__ == "__main__":
    test_csv_system()
