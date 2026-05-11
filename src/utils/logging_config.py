"""
Централизованная конфигурация логирования для всего проекта
"""

import logging
import logging.handlers
import os
from pathlib import Path


def setup_logging(
    log_file: str = "app.log",
    max_bytes: int = 10 * 1024 * 1024,  # 10MB
    backup_count: int = 5,
    level: int = logging.INFO,
) -> logging.Logger:
    """
    Настраивает централизованное логирование с ротацией файлов

    Args:
        log_file: Путь к файлу лога
        max_bytes: Максимальный размер файла перед ротацией
        backup_count: Количество backup файлов
        level: Уровень логирования

    Returns:
        Настроенный logger
    """
    # Создаем директорию для логов если не существует
    log_path = Path(log_file)
    log_path.parent.mkdir(parents=True, exist_ok=True)

    # Создаем logger
    logger = logging.getLogger()
    logger.setLevel(level)

    # Очищаем существующие handlers
    logger.handlers.clear()

    # Создаем RotatingFileHandler
    file_handler = logging.handlers.RotatingFileHandler(
        filename=log_file,
        maxBytes=max_bytes,
        backupCount=backup_count,
        encoding="utf-8",
    )

    # Создаем StreamHandler для консоли
    console_handler = logging.StreamHandler()

    # Настраиваем формат
    formatter = logging.Formatter(
        "%(asctime)s - %(name)s - %(levelname)s - %(message)s"
    )
    file_handler.setFormatter(formatter)
    console_handler.setFormatter(formatter)

    # Добавляем handlers
    logger.addHandler(file_handler)
    logger.addHandler(console_handler)

    return logger


def get_logger(name: str) -> logging.Logger:
    """
    Получает logger для конкретного модуля

    Args:
        name: Имя модуля (обычно __name__)

    Returns:
        Logger для модуля
    """
    return logging.getLogger(name)
