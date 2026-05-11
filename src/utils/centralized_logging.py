# centralized_logging.py - Централизованное логирование
import json
import logging
import logging.handlers
import os
import socket
import sys
import threading
import time
import traceback
from dataclasses import asdict, dataclass
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Optional

import requests


class LogLevel(Enum):
    DEBUG = "DEBUG"
    INFO = "INFO"
    WARNING = "WARNING"
    ERROR = "ERROR"
    CRITICAL = "CRITICAL"


@dataclass
class LogEntry:
    """Запись лога"""

    timestamp: datetime
    level: LogLevel
    message: str
    module: str
    function: str
    line_number: int
    thread_id: int
    process_id: int
    hostname: str
    extra_data: Dict[str, Any] = None

    def __post_init__(self):
        if self.extra_data is None:
            self.extra_data = {}


class JSONFormatter(logging.Formatter):
    """JSON форматтер для логов"""

    def format(self, record):
        log_entry = LogEntry(
            timestamp=datetime.fromtimestamp(record.created),
            level=LogLevel(record.levelname),
            message=record.getMessage(),
            module=record.module,
            function=record.funcName,
            line_number=record.lineno,
            thread_id=record.thread,
            process_id=record.process,
            hostname=socket.gethostname(),
            extra_data=getattr(record, "extra_data", {}),
        )

        return json.dumps(asdict(log_entry), default=str, ensure_ascii=False)


class StructuredLogger:
    """Структурированный логгер"""

    def __init__(self, name: str, level: LogLevel = LogLevel.INFO):
        self.logger = logging.getLogger(name)
        self.logger.setLevel(getattr(logging, level.value))

        # Предотвращаем дублирование логов
        if not self.logger.handlers:
            self._setup_handlers()

    def _setup_handlers(self):
        """Настраивает обработчики логов"""
        # Консольный вывод
        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setFormatter(
            logging.Formatter("%(asctime)s - %(name)s - %(levelname)s - %(message)s")
        )
        self.logger.addHandler(console_handler)

    def debug(self, message: str, **kwargs):
        """Логирует DEBUG сообщение"""
        self._log(logging.DEBUG, message, **kwargs)

    def info(self, message: str, **kwargs):
        """Логирует INFO сообщение"""
        self._log(logging.INFO, message, **kwargs)

    def warning(self, message: str, **kwargs):
        """Логирует WARNING сообщение"""
        self._log(logging.WARNING, message, **kwargs)

    def error(self, message: str, **kwargs):
        """Логирует ERROR сообщение"""
        self._log(logging.ERROR, message, **kwargs)

    def critical(self, message: str, **kwargs):
        """Логирует CRITICAL сообщение"""
        self._log(logging.CRITICAL, message, **kwargs)

    def _log(self, level: int, message: str, **kwargs):
        """Внутренний метод логирования"""
        extra_data = {
            k: v for k, v in kwargs.items() if k not in ["exc_info", "stack_info"]
        }

        self.logger.log(level, message, extra={"extra_data": extra_data})


class LogAggregator:
    """Агрегатор логов"""

    def __init__(self, buffer_size: int = 1000, flush_interval: int = 30):
        self.buffer_size = buffer_size
        self.flush_interval = flush_interval
        self.log_buffer: List[LogEntry] = []
        self.lock = threading.Lock()
        self.destinations = []
        self.is_running = False
        self.flush_thread = None

    def add_destination(self, destination):
        """Добавляет назначение для логов"""
        self.destinations.append(destination)

    def add_log(self, log_entry: LogEntry):
        """Добавляет лог в буфер"""
        with self.lock:
            self.log_buffer.append(log_entry)

            # Если буфер переполнен, сбрасываем
            if len(self.log_buffer) >= self.buffer_size:
                self._flush_buffer()

    def start(self):
        """Запускает агрегатор"""
        if self.is_running:
            return

        self.is_running = True
        self.flush_thread = threading.Thread(target=self._flush_loop, daemon=True)
        self.flush_thread.start()

    def stop(self):
        """Останавливает агрегатор"""
        self.is_running = False
        if self.flush_thread:
            self.flush_thread.join()

        # Сбрасываем оставшиеся логи
        with self.lock:
            self._flush_buffer()

    def _flush_loop(self):
        """Цикл сброса логов"""
        while self.is_running:
            time.sleep(self.flush_interval)
            with self.lock:
                if self.log_buffer:
                    self._flush_buffer()

    def _flush_buffer(self):
        """Сбрасывает буфер логов"""
        if not self.log_buffer:
            return

        logs_to_send = self.log_buffer.copy()
        self.log_buffer.clear()

        # Отправляем во все назначения
        for destination in self.destinations:
            try:
                destination.send_logs(logs_to_send)
            except Exception as e:
                print(f"Error sending logs to {destination.__class__.__name__}: {e}")


class FileLogDestination:
    """Назначение логов в файл"""

    def __init__(self, log_file: str, max_size_mb: int = 100, backup_count: int = 5):
        self.log_file = Path(log_file)
        self.log_file.parent.mkdir(parents=True, exist_ok=True)

        # Настраиваем ротацию логов
        self.handler = logging.handlers.RotatingFileHandler(
            self.log_file, maxBytes=max_size_mb * 1024 * 1024, backupCount=backup_count
        )
        self.handler.setFormatter(JSONFormatter())

    def send_logs(self, logs: List[LogEntry]):
        """Отправляет логи в файл"""
        for log_entry in logs:
            # Создаем LogRecord для форматтера
            record = logging.LogRecord(
                name=log_entry.module,
                level=getattr(logging, log_entry.level.value),
                pathname="",
                lineno=log_entry.line_number,
                msg=log_entry.message,
                args=(),
                exc_info=None,
            )
            record.thread = log_entry.thread_id
            record.process = log_entry.process_id
            record.extra_data = log_entry.extra_data

            self.handler.emit(record)


class ElasticsearchLogDestination:
    """Назначение логов в Elasticsearch"""

    def __init__(self, elasticsearch_url: str, index_name: str = "pdf-check-logs"):
        self.elasticsearch_url = elasticsearch_url
        self.index_name = index_name
        self.session = requests.Session()

    def send_logs(self, logs: List[LogEntry]):
        """Отправляет логи в Elasticsearch"""
        if not logs:
            return

        # Подготавливаем данные для bulk API
        bulk_data = []
        for log_entry in logs:
            # Метаданные для индекса
            bulk_data.append(
                {
                    "index": {
                        "_index": f"{self.index_name}-{datetime.now().strftime('%Y.%m.%d')}",
                        "_type": "_doc",
                    }
                }
            )

            # Данные лога
            bulk_data.append(asdict(log_entry))

        # Отправляем bulk запрос
        try:
            response = self.session.post(
                f"{self.elasticsearch_url}/_bulk",
                json=bulk_data,
                headers={"Content-Type": "application/json"},
            )
            response.raise_for_status()
        except Exception as e:
            print(f"Error sending logs to Elasticsearch: {e}")


class SlackLogDestination:
    """Назначение логов в Slack"""

    def __init__(
        self,
        webhook_url: str,
        channel: str = "#logs",
        min_level: LogLevel = LogLevel.ERROR,
    ):
        self.webhook_url = webhook_url
        self.channel = channel
        self.min_level = min_level

    def send_logs(self, logs: List[LogEntry]):
        """Отправляет логи в Slack (только важные)"""
        important_logs = [
            log
            for log in logs
            if log.level.value in ["ERROR", "CRITICAL"]
            or (log.level.value == "WARNING" and "error" in log.message.lower())
        ]

        if not important_logs:
            return

        # Группируем логи по уровню
        error_logs = [log for log in important_logs if log.level.value == "ERROR"]
        critical_logs = [log for log in important_logs if log.level.value == "CRITICAL"]

        # Отправляем критичные логи отдельно
        for log in critical_logs:
            self._send_slack_message(log, "danger")

        # Группируем ошибки
        if error_logs:
            self._send_slack_message(error_logs[0], "warning", count=len(error_logs))

    def _send_slack_message(self, log_entry: LogEntry, color: str, count: int = 1):
        """Отправляет сообщение в Slack"""
        try:
            payload = {
                "channel": self.channel,
                "attachments": [
                    {
                        "color": color,
                        "title": (
                            f"Log Alert ({count} similar)" if count > 1 else "Log Alert"
                        ),
                        "text": log_entry.message,
                        "fields": [
                            {
                                "title": "Level",
                                "value": log_entry.level.value,
                                "short": True,
                            },
                            {
                                "title": "Module",
                                "value": log_entry.module,
                                "short": True,
                            },
                            {
                                "title": "Function",
                                "value": log_entry.function,
                                "short": True,
                            },
                            {
                                "title": "Line",
                                "value": str(log_entry.line_number),
                                "short": True,
                            },
                        ],
                        "timestamp": int(log_entry.timestamp.timestamp()),
                    }
                ],
            }

            response = requests.post(self.webhook_url, json=payload)
            response.raise_for_status()

        except Exception as e:
            print(f"Error sending log to Slack: {e}")


class LogAnalyzer:
    """Анализатор логов"""

    def __init__(self, log_aggregator: LogAggregator):
        self.log_aggregator = log_aggregator
        self.error_patterns = {}
        self.performance_metrics = {}

    def analyze_error_patterns(self, hours: int = 24) -> Dict[str, Any]:
        """Анализирует паттерны ошибок"""
        # В реальной реализации здесь был бы анализ логов
        # Для демонстрации возвращаем заглушку
        return {
            "total_errors": 0,
            "error_rate": 0.0,
            "top_errors": [],
            "error_trend": "stable",
        }

    def analyze_performance(self, hours: int = 24) -> Dict[str, Any]:
        """Анализирует производительность"""
        return {
            "avg_response_time": 0.0,
            "slow_queries": [],
            "performance_trend": "stable",
        }


class CentralizedLoggingSystem:
    """Централизованная система логирования"""

    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self.log_aggregator = LogAggregator(
            buffer_size=config.get("buffer_size", 1000),
            flush_interval=config.get("flush_interval", 30),
        )
        self.analyzers = {}
        self.loggers = {}

        self._setup_destinations()
        self._setup_loggers()

    def _setup_destinations(self):
        """Настраивает назначения логов"""
        # Файловое логирование
        if self.config.get("file_logging", {}).get("enabled", True):
            file_dest = FileLogDestination(
                log_file=self.config["file_logging"]["log_file"],
                max_size_mb=self.config["file_logging"].get("max_size_mb", 100),
                backup_count=self.config["file_logging"].get("backup_count", 5),
            )
            self.log_aggregator.add_destination(file_dest)

        # Elasticsearch
        if self.config.get("elasticsearch", {}).get("enabled", False):
            es_dest = ElasticsearchLogDestination(
                elasticsearch_url=self.config["elasticsearch"]["url"],
                index_name=self.config["elasticsearch"].get(
                    "index_name", "pdf-check-logs"
                ),
            )
            self.log_aggregator.add_destination(es_dest)

        # Slack
        if self.config.get("slack", {}).get("enabled", False):
            slack_dest = SlackLogDestination(
                webhook_url=self.config["slack"]["webhook_url"],
                channel=self.config["slack"].get("channel", "#logs"),
                min_level=LogLevel(self.config["slack"].get("min_level", "ERROR")),
            )
            self.log_aggregator.add_destination(slack_dest)

    def _setup_loggers(self):
        """Настраивает логгеры"""
        # Основной логгер приложения
        self.loggers["app"] = StructuredLogger("pdf_check_app", LogLevel.INFO)

        # Логгер для API
        self.loggers["api"] = StructuredLogger("pdf_check_api", LogLevel.INFO)

        # Логгер для ML
        self.loggers["ml"] = StructuredLogger("pdf_check_ml", LogLevel.INFO)

        # Логгер для базы данных
        self.loggers["db"] = StructuredLogger("pdf_check_db", LogLevel.INFO)

    def get_logger(self, name: str) -> StructuredLogger:
        """Получает логгер по имени"""
        if name not in self.loggers:
            self.loggers[name] = StructuredLogger(f"pdf_check_{name}", LogLevel.INFO)
        return self.loggers[name]

    def start(self):
        """Запускает систему логирования"""
        self.log_aggregator.start()

    def stop(self):
        """Останавливает систему логирования"""
        self.log_aggregator.stop()


# Глобальная конфигурация логирования
LOGGING_CONFIG = {
    "buffer_size": 1000,
    "flush_interval": 30,
    "file_logging": {
        "enabled": True,
        "log_file": "logs/pdf_check.log",
        "max_size_mb": 100,
        "backup_count": 5,
    },
    "elasticsearch": {
        "enabled": False,
        "url": "http://localhost:9200",
        "index_name": "pdf-check-logs",
    },
    "slack": {
        "enabled": False,
        "webhook_url": "",
        "channel": "#logs",
        "min_level": "ERROR",
    },
}

# Глобальная система логирования
logging_system = CentralizedLoggingSystem(LOGGING_CONFIG)


# Функции для интеграции
def get_app_logger() -> StructuredLogger:
    """Получает логгер приложения"""
    return logging_system.get_logger("app")


def get_api_logger() -> StructuredLogger:
    """Получает логгер API"""
    return logging_system.get_logger("api")


def get_ml_logger() -> StructuredLogger:
    """Получает логгер ML"""
    return logging_system.get_logger("ml")


def get_db_logger() -> StructuredLogger:
    """Получает логгер базы данных"""
    return logging_system.get_logger("db")


def setup_logging():
    """Настраивает систему логирования"""
    logging_system.start()
    return logging_system


def shutdown_logging():
    """Останавливает систему логирования"""
    logging_system.stop()
