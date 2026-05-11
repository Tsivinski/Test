# health_monitoring.py - Система мониторинга здоровья
import asyncio
import json
import logging
import sqlite3
import threading
import time
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta
from enum import Enum
from pathlib import Path
from typing import Any, Callable, Dict, List, Optional

import aiohttp
import psutil
import requests

logger = logging.getLogger(__name__)


class HealthStatus(Enum):
    HEALTHY = "healthy"
    DEGRADED = "degraded"
    UNHEALTHY = "unhealthy"
    CRITICAL = "critical"


class CheckType(Enum):
    SYSTEM = "system"
    DATABASE = "database"
    API = "api"
    ML_MODEL = "ml_model"
    EXTERNAL = "external"
    CUSTOM = "custom"


@dataclass
class HealthCheck:
    """Проверка здоровья"""

    name: str
    check_type: CheckType
    status: HealthStatus
    message: str
    response_time_ms: float
    timestamp: datetime
    details: Dict[str, Any] = None

    def __post_init__(self):
        if self.details is None:
            self.details = {}


@dataclass
class SystemHealth:
    """Общее состояние системы"""

    overall_status: HealthStatus
    checks: List[HealthCheck]
    timestamp: datetime
    uptime_seconds: float
    version: str = "1.0.0"


class HealthChecker:
    """Базовый класс для проверок здоровья"""

    def __init__(self, name: str, check_type: CheckType, timeout: float = 5.0):
        self.name = name
        self.check_type = check_type
        self.timeout = timeout
        self.last_check = None
        self.last_status = HealthStatus.HEALTHY

    def check(self) -> HealthCheck:
        """Выполняет проверку"""
        start_time = time.time()

        try:
            result = self._perform_check()
            response_time = (time.time() - start_time) * 1000

            health_check = HealthCheck(
                name=self.name,
                check_type=self.check_type,
                status=result["status"],
                message=result["message"],
                response_time_ms=response_time,
                timestamp=datetime.now(),
                details=result.get("details", {}),
            )

            self.last_check = health_check
            self.last_status = health_check.status

            return health_check

        except Exception as e:
            response_time = (time.time() - start_time) * 1000

            health_check = HealthCheck(
                name=self.name,
                check_type=self.check_type,
                status=HealthStatus.CRITICAL,
                message=f"Check failed: {str(e)}",
                response_time_ms=response_time,
                timestamp=datetime.now(),
                details={"error": str(e)},
            )

            self.last_check = health_check
            self.last_status = health_check.status

            return health_check

    def _perform_check(self) -> Dict[str, Any]:
        """Выполняет конкретную проверку (переопределяется в подклассах)"""
        raise NotImplementedError


class SystemHealthChecker(HealthChecker):
    """Проверка системных ресурсов"""

    def __init__(self):
        super().__init__("system_resources", CheckType.SYSTEM)

    def _perform_check(self) -> Dict[str, Any]:
        """Проверяет системные ресурсы"""
        # CPU
        cpu_percent = psutil.cpu_percent(interval=1)

        # Память
        memory = psutil.virtual_memory()
        memory_percent = memory.percent

        # Диск
        disk = psutil.disk_usage("/")
        disk_percent = (disk.used / disk.total) * 100

        # Определяем статус
        if cpu_percent > 90 or memory_percent > 90 or disk_percent > 90:
            status = HealthStatus.CRITICAL
            message = "High resource usage detected"
        elif cpu_percent > 70 or memory_percent > 70 or disk_percent > 80:
            status = HealthStatus.DEGRADED
            message = "Elevated resource usage"
        else:
            status = HealthStatus.HEALTHY
            message = "System resources normal"

        return {
            "status": status,
            "message": message,
            "details": {
                "cpu_percent": cpu_percent,
                "memory_percent": memory_percent,
                "disk_percent": disk_percent,
                "memory_available_gb": memory.available / (1024**3),
                "disk_free_gb": disk.free / (1024**3),
            },
        }


class DatabaseHealthChecker(HealthChecker):
    """Проверка базы данных"""

    def __init__(self, db_path: str):
        super().__init__("database", CheckType.DATABASE)
        self.db_path = db_path

    def _perform_check(self) -> Dict[str, Any]:
        """Проверяет состояние базы данных"""
        try:
            # Подключение к БД
            conn = sqlite3.connect(self.db_path, timeout=5)
            cursor = conn.cursor()

            # Проверяем основные таблицы
            cursor.execute("SELECT name FROM sqlite_master WHERE type='table'")
            tables = [row[0] for row in cursor.fetchall()]

            expected_tables = ["checks", "companies", "users", "model_versions"]
            missing_tables = [table for table in expected_tables if table not in tables]

            if missing_tables:
                return {
                    "status": HealthStatus.CRITICAL,
                    "message": f"Missing tables: {missing_tables}",
                    "details": {"missing_tables": missing_tables},
                }

            # Проверяем количество записей
            cursor.execute("SELECT COUNT(*) FROM checks")
            checks_count = cursor.fetchone()[0]

            cursor.execute("SELECT COUNT(*) FROM companies")
            companies_count = cursor.fetchone()[0]

            # Проверяем размер БД
            db_size = Path(self.db_path).stat().st_size / (1024 * 1024)  # MB

            conn.close()

            # Определяем статус
            if db_size > 1000:  # Более 1GB
                status = HealthStatus.DEGRADED
                message = "Large database size"
            else:
                status = HealthStatus.HEALTHY
                message = "Database healthy"

            return {
                "status": status,
                "message": message,
                "details": {
                    "checks_count": checks_count,
                    "companies_count": companies_count,
                    "db_size_mb": db_size,
                    "tables_count": len(tables),
                },
            }

        except Exception as e:
            return {
                "status": HealthStatus.CRITICAL,
                "message": f"Database connection failed: {str(e)}",
                "details": {"error": str(e)},
            }


class APIHealthChecker(HealthChecker):
    """Проверка API"""

    def __init__(self, base_url: str = "http://localhost:5050"):
        super().__init__("api", CheckType.API)
        self.base_url = base_url

    def _perform_check(self) -> Dict[str, Any]:
        """Проверяет состояние API"""
        try:
            # Проверяем health endpoint
            response = requests.get(f"{self.base_url}/api/health", timeout=self.timeout)

            if response.status_code == 200:
                data = response.json()
                return {
                    "status": HealthStatus.HEALTHY,
                    "message": "API responding normally",
                    "details": data,
                }
            else:
                return {
                    "status": HealthStatus.DEGRADED,
                    "message": f"API returned status {response.status_code}",
                    "details": {"status_code": response.status_code},
                }

        except requests.exceptions.Timeout:
            return {
                "status": HealthStatus.CRITICAL,
                "message": "API timeout",
                "details": {"error": "timeout"},
            }
        except requests.exceptions.ConnectionError:
            return {
                "status": HealthStatus.CRITICAL,
                "message": "API connection failed",
                "details": {"error": "connection_error"},
            }
        except Exception as e:
            return {
                "status": HealthStatus.CRITICAL,
                "message": f"API check failed: {str(e)}",
                "details": {"error": str(e)},
            }


class MLModelHealthChecker(HealthChecker):
    """Проверка ML моделей"""

    def __init__(self):
        super().__init__("ml_models", CheckType.ML_MODEL)

    def _perform_check(self) -> Dict[str, Any]:
        """Проверяет состояние ML моделей"""
        try:
            # Проверяем базовую модель
            from src.ml.ml_model import load_model_state, load_scaler

            basic_model = load_model_state()
            basic_scaler = load_scaler()

            # Проверяем улучшенную модель
            from src.ml.enhanced_ml_model import load_enhanced_model

            enhanced_loaded = load_enhanced_model()

            # Проверяем многозадачную модель
            from src.ml.multitask_model import load_multitask_model

            multitask_model, multitask_scaler, bank_encoder, status_encoder = (
                load_multitask_model()
            )

            models_status = {
                "basic_model": basic_model is not None,
                "basic_scaler": basic_scaler is not None,
                "enhanced_model": enhanced_loaded,
                "multitask_model": multitask_model is not None,
                "multitask_scaler": multitask_scaler is not None,
            }

            loaded_models = sum(1 for status in models_status.values() if status)
            total_models = len(models_status)

            if loaded_models == 0:
                status = HealthStatus.CRITICAL
                message = "No ML models loaded"
            elif loaded_models < total_models:
                status = HealthStatus.DEGRADED
                message = f"Only {loaded_models}/{total_models} models loaded"
            else:
                status = HealthStatus.HEALTHY
                message = "All ML models loaded"

            return {"status": status, "message": message, "details": models_status}

        except Exception as e:
            return {
                "status": HealthStatus.CRITICAL,
                "message": f"ML model check failed: {str(e)}",
                "details": {"error": str(e)},
            }


class ExternalServiceHealthChecker(HealthChecker):
    """Проверка внешних сервисов"""

    def __init__(self, service_name: str, url: str):
        super().__init__(f"external_{service_name}", CheckType.EXTERNAL)
        self.service_name = service_name
        self.url = url

    def _perform_check(self) -> Dict[str, Any]:
        """Проверяет внешний сервис"""
        try:
            response = requests.get(self.url, timeout=self.timeout)

            if response.status_code == 200:
                return {
                    "status": HealthStatus.HEALTHY,
                    "message": f"{self.service_name} is responding",
                    "details": {"status_code": response.status_code},
                }
            else:
                return {
                    "status": HealthStatus.DEGRADED,
                    "message": f"{self.service_name} returned status {response.status_code}",
                    "details": {"status_code": response.status_code},
                }

        except Exception as e:
            return {
                "status": HealthStatus.CRITICAL,
                "message": f"{self.service_name} is unreachable: {str(e)}",
                "details": {"error": str(e)},
            }


class CustomHealthChecker(HealthChecker):
    """Пользовательская проверка"""

    def __init__(self, name: str, check_function: Callable):
        super().__init__(name, CheckType.CUSTOM)
        self.check_function = check_function

    def _perform_check(self) -> Dict[str, Any]:
        """Выполняет пользовательскую проверку"""
        try:
            result = self.check_function()

            if isinstance(result, dict):
                return result
            elif isinstance(result, bool):
                return {
                    "status": (
                        HealthStatus.HEALTHY if result else HealthStatus.UNHEALTHY
                    ),
                    "message": (
                        "Custom check passed" if result else "Custom check failed"
                    ),
                    "details": {},
                }
            else:
                return {
                    "status": HealthStatus.HEALTHY,
                    "message": "Custom check completed",
                    "details": {"result": str(result)},
                }

        except Exception as e:
            return {
                "status": HealthStatus.CRITICAL,
                "message": f"Custom check failed: {str(e)}",
                "details": {"error": str(e)},
            }


class HealthMonitor:
    """Монитор здоровья системы"""

    def __init__(self, check_interval: int = 30):
        self.check_interval = check_interval
        self.checkers: List[HealthChecker] = []
        self.health_history: List[SystemHealth] = []
        self.is_running = False
        self.monitor_thread = None
        self.start_time = time.time()

    def add_checker(self, checker: HealthChecker):
        """Добавляет проверку"""
        self.checkers.append(checker)
        logger.info(f"Added health checker: {checker.name}")

    def remove_checker(self, name: str):
        """Удаляет проверку"""
        self.checkers = [c for c in self.checkers if c.name != name]
        logger.info(f"Removed health checker: {name}")

    def run_health_checks(self) -> SystemHealth:
        """Выполняет все проверки здоровья"""
        checks = []

        for checker in self.checkers:
            try:
                health_check = checker.check()
                checks.append(health_check)
            except Exception as e:
                logger.error(f"Health check {checker.name} failed: {e}")
                checks.append(
                    HealthCheck(
                        name=checker.name,
                        check_type=checker.check_type,
                        status=HealthStatus.CRITICAL,
                        message=f"Check execution failed: {str(e)}",
                        response_time_ms=0.0,
                        timestamp=datetime.now(),
                    )
                )

        # Определяем общий статус
        if not checks:
            overall_status = HealthStatus.UNHEALTHY
        else:
            statuses = [check.status for check in checks]

            if HealthStatus.CRITICAL in statuses:
                overall_status = HealthStatus.CRITICAL
            elif HealthStatus.UNHEALTHY in statuses:
                overall_status = HealthStatus.UNHEALTHY
            elif HealthStatus.DEGRADED in statuses:
                overall_status = HealthStatus.DEGRADED
            else:
                overall_status = HealthStatus.HEALTHY

        system_health = SystemHealth(
            overall_status=overall_status,
            checks=checks,
            timestamp=datetime.now(),
            uptime_seconds=time.time() - self.start_time,
        )

        # Сохраняем в историю
        self.health_history.append(system_health)

        # Ограничиваем размер истории
        if len(self.health_history) > 1000:
            self.health_history = self.health_history[-1000:]

        return system_health

    def start_monitoring(self):
        """Запускает мониторинг"""
        if self.is_running:
            return

        self.is_running = True
        self.monitor_thread = threading.Thread(target=self._monitor_loop, daemon=True)
        self.monitor_thread.start()
        logger.info("Health monitoring started")

    def stop_monitoring(self):
        """Останавливает мониторинг"""
        self.is_running = False
        if self.monitor_thread:
            self.monitor_thread.join()
        logger.info("Health monitoring stopped")

    def _monitor_loop(self):
        """Цикл мониторинга"""
        while self.is_running:
            try:
                self.run_health_checks()
                time.sleep(self.check_interval)
            except Exception as e:
                logger.error(f"Health monitoring error: {e}")
                time.sleep(self.check_interval)

    def get_current_health(self) -> SystemHealth:
        """Получает текущее состояние здоровья"""
        if not self.health_history:
            return self.run_health_checks()
        return self.health_history[-1]

    def get_health_history(self, hours: int = 24) -> List[SystemHealth]:
        """Получает историю здоровья"""
        cutoff_time = datetime.now() - timedelta(hours=hours)
        return [
            health for health in self.health_history if health.timestamp >= cutoff_time
        ]

    def get_health_summary(self) -> Dict[str, Any]:
        """Получает сводку здоровья"""
        current_health = self.get_current_health()

        # Статистика по статусам
        status_counts = {}
        for check in current_health.checks:
            status = check.status.value
            status_counts[status] = status_counts.get(status, 0) + 1

        # Среднее время ответа
        avg_response_time = (
            sum(check.response_time_ms for check in current_health.checks)
            / len(current_health.checks)
            if current_health.checks
            else 0
        )

        return {
            "overall_status": current_health.overall_status.value,
            "timestamp": current_health.timestamp.isoformat(),
            "uptime_seconds": current_health.uptime_seconds,
            "checks_count": len(current_health.checks),
            "status_counts": status_counts,
            "avg_response_time_ms": avg_response_time,
            "checks": [asdict(check) for check in current_health.checks],
        }


# Глобальный монитор здоровья
health_monitor = HealthMonitor(check_interval=30)


def setup_health_monitoring():
    """Настраивает мониторинг здоровья"""
    # Добавляем стандартные проверки
    health_monitor.add_checker(SystemHealthChecker())
    health_monitor.add_checker(DatabaseHealthChecker("checks.db"))
    health_monitor.add_checker(APIHealthChecker())
    health_monitor.add_checker(MLModelHealthChecker())

    # Запускаем мониторинг
    health_monitor.start_monitoring()

    return health_monitor


def get_health_status() -> Dict[str, Any]:
    """Получает статус здоровья"""
    return health_monitor.get_health_summary()


def add_custom_health_check(name: str, check_function: Callable):
    """Добавляет пользовательскую проверку здоровья"""
    checker = CustomHealthChecker(name, check_function)
    health_monitor.add_checker(checker)
    return checker


# Интеграция с Flask
def create_health_endpoint(app):
    """Создает endpoint для проверки здоровья"""

    @app.route("/api/health", methods=["GET"])
    def health_endpoint():
        """Endpoint для проверки здоровья"""
        try:
            health_summary = get_health_status()

            # Определяем HTTP статус
            if health_summary["overall_status"] == "healthy":
                status_code = 200
            elif health_summary["overall_status"] == "degraded":
                status_code = 200  # 200 но с предупреждением
            else:
                status_code = 503  # Service Unavailable

            return health_summary, status_code

        except Exception as e:
            return {
                "overall_status": "critical",
                "error": str(e),
                "timestamp": datetime.now().isoformat(),
            }, 503
