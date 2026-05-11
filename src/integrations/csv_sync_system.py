#!/usr/bin/env python3
"""
Система автоматической синхронизации CSV с базой данных
"""

import csv
import json
import os
import sqlite3
import threading
import time
from datetime import datetime
from pathlib import Path


class CSVSyncSystem:
    """Система синхронизации CSV с базой данных"""

    def __init__(self, db_path="checks.db", sync_interval=30):
        self.db_path = db_path
        self.sync_interval = sync_interval  # секунды
        self.companies_dir = Path("companies")
        self.companies_dir.mkdir(exist_ok=True)
        self.sync_thread = None
        self.running = False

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
            "Company_ID",
            "User_ID",
        ]

    def start_sync(self):
        """Запускает автоматическую синхронизацию"""
        if self.running:
            print("⚠️ Синхронизация уже запущена")
            return

        self.running = True
        self.sync_thread = threading.Thread(target=self._sync_loop, daemon=True)
        self.sync_thread.start()
        print(
            f"🔄 Автоматическая синхронизация запущена (интервал: {self.sync_interval}с)"
        )

    def stop_sync(self):
        """Останавливает синхронизацию"""
        self.running = False
        if self.sync_thread:
            self.sync_thread.join()
        print("⏹️ Синхронизация остановлена")

    def _sync_loop(self):
        """Основной цикл синхронизации"""
        while self.running:
            try:
                self.sync_all_companies()
                time.sleep(self.sync_interval)
            except Exception as e:
                print(f"❌ Ошибка синхронизации: {e}")
                time.sleep(5)  # Пауза при ошибке

    def sync_all_companies(self):
        """Синхронизирует все компании"""
        try:
            # Получаем все компании из базы данных
            companies = self._get_companies_from_db()

            for company in companies:
                company_id = company["id"]
                company_name = company["name"]

                # Синхронизируем данные компании
                self.sync_company_data(company_id, company_name)

        except Exception as e:
            print(f"❌ Ошибка синхронизации компаний: {e}")

    def sync_company_data(self, company_id, company_name):
        """Синхронизирует данные конкретной компании"""
        try:
            # Получаем чеки компании из базы данных
            checks = self._get_company_checks_from_db(company_id)

            if not checks:
                return

            # Создаем папку компании
            company_dir = self.companies_dir / company_name
            company_dir.mkdir(exist_ok=True)

            # Создаем CSV файл
            csv_file = company_dir / "checks.csv"

            # Записываем данные в CSV
            with open(csv_file, "w", newline="", encoding="utf-8") as f:
                writer = csv.writer(f)
                writer.writerow(self.headers)

                for check in checks:
                    row = [
                        check.get("id", ""),
                        check.get("filename", ""),
                        check.get("issuer_bank", ""),
                        check.get("amount", ""),
                        check.get("date_str", ""),
                        check.get("time_str", ""),
                        check.get("status_operation", ""),
                        check.get("authenticity", ""),
                        check.get("probability", ""),
                        check.get("label", ""),
                        check.get("created_at", ""),
                        check.get("file_path", ""),
                        check.get("company_id", ""),
                        check.get("user_id", ""),
                    ]
                    writer.writerow(row)

            print(
                f"✅ Синхронизировано {len(checks)} чеков для компании '{company_name}'"
            )

        except Exception as e:
            print(f"❌ Ошибка синхронизации компании {company_name}: {e}")

    def _get_companies_from_db(self):
        """Получает список компаний из базы данных"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()

            cursor.execute("SELECT id, name FROM companies")
            companies = []

            for row in cursor.fetchall():
                companies.append({"id": row[0], "name": row[1]})

            conn.close()
            return companies

        except Exception as e:
            print(f"❌ Ошибка получения компаний из БД: {e}")
            return []

    def _get_company_checks_from_db(self, company_id):
        """Получает чеки компании из базы данных"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()

            cursor.execute(
                """
                SELECT id, filename, issuer_bank, amount, date_str, time_str,
                       status_operation, authenticity, probability, label,
                       created_at, file_path, company_id, user_id
                FROM checks 
                WHERE company_id = ?
                ORDER BY created_at DESC
            """,
                (company_id,),
            )

            checks = []
            for row in cursor.fetchall():
                checks.append(
                    {
                        "id": row[0],
                        "filename": row[1],
                        "issuer_bank": row[2],
                        "amount": row[3],
                        "date_str": row[4],
                        "time_str": row[5],
                        "status_operation": row[6],
                        "authenticity": row[7],
                        "probability": row[8],
                        "label": row[9],
                        "created_at": row[10],
                        "file_path": row[11],
                        "company_id": row[13],
                        "user_id": row[14],
                    }
                )

            conn.close()
            return checks

        except Exception as e:
            print(f"❌ Ошибка получения чеков из БД: {e}")
            return []

    def force_sync_company(self, company_name):
        """Принудительная синхронизация конкретной компании"""
        try:
            # Находим ID компании по имени
            companies = self._get_companies_from_db()
            company_id = None

            for company in companies:
                if company["name"] == company_name:
                    company_id = company["id"]
                    break

            if company_id:
                self.sync_company_data(company_id, company_name)
                print(f"✅ Принудительная синхронизация завершена для '{company_name}'")
            else:
                print(f"❌ Компания '{company_name}' не найдена в базе данных")

        except Exception as e:
            print(f"❌ Ошибка принудительной синхронизации: {e}")

    def get_sync_status(self):
        """Получает статус синхронизации"""
        try:
            companies = self._get_companies_from_db()
            total_companies = len(companies)

            synced_companies = 0
            for company in companies:
                company_dir = self.companies_dir / company["name"]
                csv_file = company_dir / "checks.csv"
                if csv_file.exists():
                    synced_companies += 1

            return {
                "running": self.running,
                "total_companies": total_companies,
                "synced_companies": synced_companies,
                "sync_interval": self.sync_interval,
            }

        except Exception as e:
            print(f"❌ Ошибка получения статуса: {e}")
            return {"running": False, "error": str(e)}


def test_sync_system():
    """Тестирование системы синхронизации"""
    print("🧪 ТЕСТИРОВАНИЕ СИСТЕМЫ СИНХРОНИЗАЦИИ")
    print("=" * 50)

    # Создаем систему синхронизации
    sync_system = CSVSyncSystem(sync_interval=10)  # 10 секунд для теста

    # Запускаем синхронизацию
    sync_system.start_sync()

    # Ждем немного
    time.sleep(15)

    # Проверяем статус
    status = sync_system.get_sync_status()
    print(f"📊 Статус синхронизации: {status}")

    # Останавливаем синхронизацию
    sync_system.stop_sync()

    print("✅ Тест завершен")


if __name__ == "__main__":
    test_sync_system()
