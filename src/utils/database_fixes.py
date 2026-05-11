# Исправления проблем с базой данных

import json
import logging
import sqlite3
from contextlib import contextmanager
from datetime import datetime
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)


class DatabaseManager:
    """Менеджер базы данных с исправлениями"""

    def __init__(self, db_file: str = "checks.db"):
        self.db_file = db_file
        self._init_database()

    def _init_database(self):
        """Инициализация БД с правильной схемой"""
        with self.get_connection() as conn:
            cursor = conn.cursor()

            # Создаем таблицы с правильными индексами
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS companies (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT UNIQUE NOT NULL,
                    password_hash TEXT NOT NULL,
                    csv_file_path TEXT,
                    pdf_folder_path TEXT,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP
                )
            """
            )

            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    telegram_id INTEGER UNIQUE NOT NULL,
                    first_name TEXT NOT NULL,
                    last_name TEXT NOT NULL,
                    company_id INTEGER NOT NULL,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (company_id) REFERENCES companies(id)
                )
            """
            )

            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS checks (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    company_id INTEGER NOT NULL,
                    user_id INTEGER NOT NULL,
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
                    operation_dt TEXT,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                    updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (company_id) REFERENCES companies(id),
                    FOREIGN KEY (user_id) REFERENCES users(id)
                )
            """
            )

            # Создаем индексы для производительности
            cursor.execute(
                "CREATE INDEX IF NOT EXISTS idx_checks_label ON checks(label)"
            )
            cursor.execute(
                "CREATE INDEX IF NOT EXISTS idx_checks_issuer ON checks(issuer_bank)"
            )
            cursor.execute(
                "CREATE INDEX IF NOT EXISTS idx_checks_created ON checks(created_at)"
            )
            cursor.execute(
                "CREATE INDEX IF NOT EXISTS idx_checks_company ON checks(company_id)"
            )
            cursor.execute(
                "CREATE INDEX IF NOT EXISTS idx_checks_user ON checks(user_id)"
            )
            cursor.execute(
                "CREATE INDEX IF NOT EXISTS idx_checks_authenticity ON checks(authenticity)"
            )

            # Создаем таблицу версий моделей
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS model_versions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    version TEXT UNIQUE NOT NULL,
                    model_type TEXT NOT NULL,
                    feature_keys_hash TEXT,
                    accuracy REAL,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                    is_active INTEGER DEFAULT 0
                )
            """
            )

            # Создаем таблицу очереди API
            cursor.execute(
                """
                CREATE TABLE IF NOT EXISTS gapi_queue (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    operation TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    attempts INTEGER DEFAULT 0,
                    last_error TEXT,
                    created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                    updated_at TEXT DEFAULT CURRENT_TIMESTAMP
                )
            """
            )

            conn.commit()

    @contextmanager
    def get_connection(self):
        """Контекстный менеджер для соединений с БД"""
        conn = None
        try:
            conn = sqlite3.connect(self.db_file, timeout=30)
            conn.row_factory = sqlite3.Row

            # Оптимизации SQLite
            conn.execute("PRAGMA journal_mode=WAL")
            conn.execute("PRAGMA synchronous=NORMAL")
            conn.execute("PRAGMA cache_size=10000")
            conn.execute("PRAGMA temp_store=MEMORY")
            conn.execute("PRAGMA mmap_size=268435456")

            yield conn
        except Exception as e:
            if conn:
                conn.rollback()
            logger.error(f"Database error: {e}")
            raise
        finally:
            if conn:
                conn.close()

    def execute_query(self, query: str, params: tuple = None) -> List[Dict]:
        """Безопасное выполнение запросов"""
        with self.get_connection() as conn:
            cursor = conn.cursor()
            if params:
                cursor.execute(query, params)
            else:
                cursor.execute(query)

            rows = cursor.fetchall()
            return [dict(row) for row in rows]

    def execute_transaction(self, queries: List[tuple]) -> bool:
        """Выполнение транзакции"""
        with self.get_connection() as conn:
            try:
                cursor = conn.cursor()
                for query, params in queries:
                    if params:
                        cursor.execute(query, params)
                    else:
                        cursor.execute(query)
                conn.commit()
                return True
            except Exception as e:
                conn.rollback()
                logger.error(f"Transaction error: {e}")
                return False

    def get_checks_optimized(
        self, page: int = 1, page_size: int = 10, filters: Dict = None
    ) -> Dict:
        """Оптимизированное получение чеков"""
        offset = (page - 1) * page_size

        # Базовый запрос с JOIN для производительности
        base_query = """
            SELECT c.*, co.name as company_name, u.first_name, u.last_name
            FROM checks c
            LEFT JOIN companies co ON c.company_id = co.id
            LEFT JOIN users u ON c.user_id = u.id
        """

        where_conditions = []
        params = []

        if filters:
            if filters.get("id"):
                where_conditions.append("c.id = ?")
                params.append(filters["id"])

            if filters.get("bank"):
                where_conditions.append("c.issuer_bank = ?")
                params.append(filters["bank"])

            if filters.get("label") is not None:
                where_conditions.append("c.label = ?")
                params.append(filters["label"])

        if where_conditions:
            base_query += " WHERE " + " AND ".join(where_conditions)

        # Подсчет общего количества
        count_query = f"SELECT COUNT(*) FROM checks c{' WHERE ' + ' AND '.join(where_conditions) if where_conditions else ''}"
        total_count = self.execute_query(count_query, params)[0]["COUNT(*)"]

        # Основной запрос с пагинацией
        query = f"{base_query} ORDER BY c.created_at DESC LIMIT ? OFFSET ?"
        params.extend([page_size, offset])

        data = self.execute_query(query, params)

        return {
            "data": data,
            "page": page,
            "page_size": page_size,
            "total": total_count,
            "total_pages": (total_count + page_size - 1) // page_size,
        }

    def get_stats_optimized(self) -> Dict:
        """Оптимизированная статистика"""
        with self.get_connection() as conn:
            cursor = conn.cursor()

            # Один запрос для всей статистики
            cursor.execute(
                """
                SELECT 
                    COUNT(*) as total,
                    COUNT(CASE WHEN label = 1 OR label = 'Original' THEN 1 END) as originals,
                    COUNT(CASE WHEN label = 0 OR label = 'Fake' THEN 1 END) as fakes,
                    COUNT(CASE WHEN label = 2 OR label = 'Suspicious' THEN 1 END) as suspicious,
                    COUNT(CASE WHEN label IS NULL THEN 1 END) as unlabeled
                FROM checks
            """
            )
            stats = dict(cursor.fetchone())

            # Статистика по банкам
            cursor.execute(
                """
                SELECT issuer_bank, COUNT(*) as count 
                FROM checks 
                WHERE issuer_bank IS NOT NULL AND issuer_bank != ''
                GROUP BY issuer_bank
            """
            )
            banks_data = cursor.fetchall()
            banks = {row[0]: row[1] for row in banks_data}

            # Версия модели
            cursor.execute(
                """
                SELECT version FROM model_versions 
                WHERE is_active = 1 
                ORDER BY created_at DESC LIMIT 1
            """
            )
            model_version_row = cursor.fetchone()
            model_version = model_version_row[0] if model_version_row else "Не обучена"

            return {
                "total": stats["total"],
                "originals": stats["originals"],
                "fakes": stats["fakes"],
                "suspicious": stats["suspicious"],
                "unlabeled": stats["unlabeled"],
                "banks": banks,
                "model_version": model_version,
            }

    def update_check_label(self, check_id: int, label: int) -> bool:
        """Обновление метки чека с транзакцией"""
        queries = [
            (
                "UPDATE checks SET label = ?, updated_at = ? WHERE id = ?",
                (label, datetime.now().isoformat(), check_id),
            ),
            (
                "UPDATE checks SET authenticity = ? WHERE id = ?",
                (self._get_authenticity_from_label(label), check_id),
            ),
            (
                "UPDATE checks SET verdicts = ? WHERE id = ?",
                (self._get_verdicts_from_label(label), check_id),
            ),
        ]

        return self.execute_transaction(queries)

    def _get_authenticity_from_label(self, label: int) -> str:
        """Получение authenticity из label"""
        if label == 1:
            return "Оригинал"
        elif label == 0:
            return "Подделка"
        elif label == 2:
            return "Подозрительный"
        return "Неизвестно"

    def _get_verdicts_from_label(self, label: int) -> str:
        """Получение verdicts из label"""
        if label == 1:
            return "[]"  # Оригинал - нет вердиктов
        elif label == 0:
            return '["Подделка"]'
        elif label == 2:
            return '["Подозрительный"]'
        return "[]"


# Глобальный экземпляр менеджера БД
db_manager = DatabaseManager()
