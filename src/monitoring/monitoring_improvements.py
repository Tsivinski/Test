# Улучшения мониторинга и логирования

import json
import logging
import os
import time
from datetime import datetime, timedelta
from functools import wraps

import psutil
from flask import g, request

# Настройка логирования
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
    handlers=[logging.FileHandler("app.log"), logging.StreamHandler()],
)

logger = logging.getLogger(__name__)


class SystemMonitor:
    """Мониторинг системных ресурсов"""

    def __init__(self):
        self.metrics = {
            "requests": 0,
            "errors": 0,
            "response_times": [],
            "memory_usage": [],
            "cpu_usage": [],
        }
        self.start_time = time.time()

    def record_request(self, endpoint, method, response_time, status_code):
        """Запись метрик запроса"""
        self.metrics["requests"] += 1

        if status_code >= 400:
            self.metrics["errors"] += 1

        self.metrics["response_times"].append(response_time)

        # Ограничиваем размер списка
        if len(self.metrics["response_times"]) > 1000:
            self.metrics["response_times"] = self.metrics["response_times"][-500:]

    def get_system_metrics(self):
        """Получение системных метрик"""
        try:
            # Использование памяти
            memory = psutil.virtual_memory()
            memory_usage = memory.percent

            # Использование CPU
            cpu_usage = psutil.cpu_percent(interval=1)

            # Использование диска
            disk = psutil.disk_usage("/")
            disk_usage = (disk.used / disk.total) * 100

            # Время работы
            uptime = time.time() - self.start_time

            return {
                "memory_usage": memory_usage,
                "cpu_usage": cpu_usage,
                "disk_usage": disk_usage,
                "uptime": uptime,
                "requests_total": self.metrics["requests"],
                "errors_total": self.metrics["errors"],
                "avg_response_time": (
                    sum(self.metrics["response_times"])
                    / len(self.metrics["response_times"])
                    if self.metrics["response_times"]
                    else 0
                ),
            }
        except Exception as e:
            logger.error(f"Ошибка получения метрик: {e}")
            return {}

    def get_health_status(self):
        """Получение статуса здоровья системы"""
        metrics = self.get_system_metrics()

        health = {
            "status": "healthy",
            "timestamp": datetime.now().isoformat(),
            "metrics": metrics,
        }

        # Проверяем критические метрики
        if metrics.get("memory_usage", 0) > 90:
            health["status"] = "warning"
            health["issues"] = health.get("issues", [])
            health["issues"].append("Высокое использование памяти")

        if metrics.get("cpu_usage", 0) > 90:
            health["status"] = "warning"
            health["issues"] = health.get("issues", [])
            health["issues"].append("Высокое использование CPU")

        if metrics.get("errors_total", 0) > 0:
            error_rate = metrics["errors_total"] / max(metrics["requests_total"], 1)
            if error_rate > 0.1:  # 10% ошибок
                health["status"] = "critical"
                health["issues"] = health.get("issues", [])
                health["issues"].append(f"Высокий уровень ошибок: {error_rate:.2%}")

        return health


# Глобальный монитор
system_monitor = SystemMonitor()


def monitor_request(f):
    """Декоратор для мониторинга запросов"""

    @wraps(f)
    def decorated_function(*args, **kwargs):
        start_time = time.time()

        try:
            result = f(*args, **kwargs)
            response_time = time.time() - start_time

            # Записываем метрики
            system_monitor.record_request(
                endpoint=request.endpoint,
                method=request.method,
                response_time=response_time,
                status_code=200,
            )

            return result

        except Exception as e:
            response_time = time.time() - start_time

            # Записываем ошибку
            system_monitor.record_request(
                endpoint=request.endpoint,
                method=request.method,
                response_time=response_time,
                status_code=500,
            )

            logger.error(f"Ошибка в {request.endpoint}: {str(e)}")
            raise e

    return decorated_function


class DatabaseMonitor:
    """Мониторинг базы данных"""

    @staticmethod
    def get_db_metrics():
        """Получение метрик БД"""
        try:
            import sqlite3

            conn = sqlite3.connect("checks.db")
            cur = conn.cursor()

            # Размер БД
            db_size = os.path.getsize("checks.db")

            # Количество записей
            cur.execute("SELECT COUNT(*) FROM checks")
            total_checks = cur.fetchone()[0]

            # Статистика по меткам
            cur.execute("SELECT label, COUNT(*) FROM checks GROUP BY label")
            label_stats = dict(cur.fetchall())

            # Статистика по банкам
            cur.execute("SELECT issuer_bank, COUNT(*) FROM checks GROUP BY issuer_bank")
            bank_stats = dict(cur.fetchall())

            conn.close()

            return {
                "db_size_mb": round(db_size / (1024 * 1024), 2),
                "total_checks": total_checks,
                "label_distribution": label_stats,
                "bank_distribution": bank_stats,
            }

        except Exception as e:
            logger.error(f"Ошибка получения метрик БД: {e}")
            return {}

    @staticmethod
    def optimize_database():
        """Оптимизация базы данных"""
        try:
            import sqlite3

            conn = sqlite3.connect("checks.db")
            cur = conn.cursor()

            # Анализ и оптимизация
            cur.execute("ANALYZE")
            cur.execute("VACUUM")

            conn.close()
            logger.info("База данных оптимизирована")

        except Exception as e:
            logger.error(f"Ошибка оптимизации БД: {e}")


class APIMonitor:
    """Мониторинг API"""

    def __init__(self):
        self.endpoint_stats = {}

    def record_endpoint_call(self, endpoint, method, response_time, status_code):
        """Запись вызова endpoint"""
        key = f"{method}:{endpoint}"

        if key not in self.endpoint_stats:
            self.endpoint_stats[key] = {
                "calls": 0,
                "total_time": 0,
                "errors": 0,
                "last_called": None,
            }

        stats = self.endpoint_stats[key]
        stats["calls"] += 1
        stats["total_time"] += response_time
        stats["last_called"] = datetime.now().isoformat()

        if status_code >= 400:
            stats["errors"] += 1

    def get_endpoint_stats(self):
        """Получение статистики endpoints"""
        result = {}

        for endpoint, stats in self.endpoint_stats.items():
            result[endpoint] = {
                "calls": stats["calls"],
                "avg_response_time": stats["total_time"] / stats["calls"],
                "error_rate": stats["errors"] / stats["calls"],
                "last_called": stats["last_called"],
            }

        return result


# Глобальный монитор API
api_monitor = APIMonitor()

# Пример использования в app.py:
"""
from src.monitoring.monitoring_improvements import monitor_request, system_monitor, api_monitor, DatabaseMonitor

@app.route("/api/checks")
@require_auth
@monitor_request
def api_checks():
    # Ваш код здесь
    pass

@app.route("/api/health")
def health_check():
    return jsonify(system_monitor.get_health_status())

@app.route("/api/metrics")
@require_auth
def get_metrics():
    return jsonify({
        'system': system_monitor.get_system_metrics(),
        'database': DatabaseMonitor.get_db_metrics(),
        'api': api_monitor.get_endpoint_stats()
    })

@app.route("/api/optimize")
@require_auth
def optimize_system():
    DatabaseMonitor.optimize_database()
    return jsonify({"message": "Система оптимизирована"})
"""
