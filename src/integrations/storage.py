#!/usr/bin/env python3
"""
Система хранения данных в CSV файлах
Чистая реализация без Google интеграций
"""

import csv
import os
import shutil
from datetime import datetime
from pathlib import Path


class StorageSystem:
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

    def save_file(self, file_path, folder_path):
        """Сохраняет PDF файл локально"""
        try:
            filename = os.path.basename(file_path)
            local_path = os.path.join(folder_path, filename)
            shutil.copy2(file_path, local_path)
            print(f"✅ PDF сохранен: {local_path}")
            return f"file://{os.path.abspath(local_path)}"
        except Exception as e:
            print(f"❌ Ошибка сохранения PDF: {e}")
            return ""

    def append_row(self, csv_path, row_values):
        """Добавляет строку в CSV файл"""
        try:
            with open(csv_path, "a", newline="", encoding="utf-8") as f:
                writer = csv.writer(f)
                writer.writerow(row_values)
            print(f"✅ Данные добавлены в {csv_path}")
            return True
        except Exception as e:
            print(f"❌ Ошибка записи в CSV: {e}")
            return False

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


# Глобальный экземпляр системы хранения
storage = StorageSystem()


def create_company_resources(company_name):
    """Создает ресурсы для компании"""
    return storage.create_company_resources(company_name)


def save_file(file_path, folder_path):
    """Сохраняет PDF файл локально"""
    return storage.save_file(file_path, folder_path)


def append_row(csv_path, row_values):
    """Добавляет строку в CSV файл"""
    return storage.append_row(csv_path, row_values)


def test_storage_system():
    """Тестирование системы хранения"""
    print("🧪 ТЕСТИРОВАНИЕ СИСТЕМЫ ХРАНЕНИЯ")
    print("=" * 50)

    # Создаем ресурсы для тестовой компании
    csv_file, pdf_dir = create_company_resources("Test Company")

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
    ]

    append_row(csv_file, test_data)

    # Получаем статистику
    stats = storage.get_company_stats("Test Company")
    print(f"📊 Статистика: {stats}")

    # Получаем чеки
    checks = storage.get_company_checks("Test Company")
    print(f"📋 Чеков: {len(checks)}")

    print("✅ Система хранения работает!")


if __name__ == "__main__":
    test_storage_system()
