"""
Централизованная обработка исключений для проекта
"""

import logging
import traceback
from functools import wraps
from typing import Any, Dict, Optional


class PDFCheckAuthError(Exception):
    """Базовое исключение для проекта"""

    pass


class DatabaseError(PDFCheckAuthError):
    """Ошибки базы данных"""

    pass


class ValidationError(PDFCheckAuthError):
    """Ошибки валидации данных"""

    pass


class AuthenticationError(PDFCheckAuthError):
    """Ошибки аутентификации"""

    pass


class FileProcessingError(PDFCheckAuthError):
    """Ошибки обработки файлов"""

    pass


class MLModelError(PDFCheckAuthError):
    """Ошибки ML модели"""

    pass


def handle_database_errors(func):
    """Декоратор для обработки ошибок базы данных"""

    @wraps(func)
    def wrapper(*args, **kwargs):
        try:
            return func(*args, **kwargs)
        except Exception as e:
            logging.error(f"Database error in {func.__name__}: {str(e)}")
            raise DatabaseError(f"Database operation failed: {str(e)}") from e

    return wrapper


def handle_file_processing_errors(func):
    """Декоратор для обработки ошибок файлов"""

    @wraps(func)
    def wrapper(*args, **kwargs):
        try:
            return func(*args, **kwargs)
        except FileNotFoundError as e:
            logging.error(f"File not found in {func.__name__}: {str(e)}")
            raise FileProcessingError(f"File not found: {str(e)}") from e
        except PermissionError as e:
            logging.error(f"Permission denied in {func.__name__}: {str(e)}")
            raise FileProcessingError(f"Permission denied: {str(e)}") from e
        except Exception as e:
            logging.error(f"File processing error in {func.__name__}: {str(e)}")
            raise FileProcessingError(f"File processing failed: {str(e)}") from e

    return wrapper


def handle_ml_errors(func):
    """Декоратор для обработки ошибок ML"""

    @wraps(func)
    def wrapper(*args, **kwargs):
        try:
            return func(*args, **kwargs)
        except Exception as e:
            logging.error(f"ML error in {func.__name__}: {str(e)}")
            raise MLModelError(f"ML operation failed: {str(e)}") from e

    return wrapper


def safe_execute(func, *args, default_return: Any = None, **kwargs) -> Any:
    """
    Безопасное выполнение функции с обработкой исключений

    Args:
        func: Функция для выполнения
        *args: Аргументы функции
        default_return: Значение по умолчанию при ошибке
        **kwargs: Именованные аргументы функции

    Returns:
        Результат функции или default_return при ошибке
    """
    try:
        return func(*args, **kwargs)
    except Exception as e:
        logging.error(f"Error in safe_execute for {func.__name__}: {str(e)}")
        return default_return


def log_exception(logger: logging.Logger, message: str, exception: Exception) -> None:
    """
    Логирует исключение с полным traceback

    Args:
        logger: Logger для записи
        message: Сообщение об ошибке
        exception: Исключение для логирования
    """
    logger.error(f"{message}: {str(exception)}")
    logger.error(f"Traceback: {traceback.format_exc()}")


def validate_required_fields(data: Dict[str, Any], required_fields: list) -> None:
    """
    Валидирует наличие обязательных полей

    Args:
        data: Словарь с данными
        required_fields: Список обязательных полей

    Raises:
        ValidationError: Если отсутствуют обязательные поля
    """
    missing_fields = [
        field for field in required_fields if field not in data or data[field] is None
    ]
    if missing_fields:
        raise ValidationError(f"Missing required fields: {', '.join(missing_fields)}")


def validate_telegram_id(telegram_id: Any) -> None:
    """
    Валидирует Telegram ID

    Args:
        telegram_id: ID для валидации

    Raises:
        ValidationError: Если ID невалидный
    """
    if not isinstance(telegram_id, int) or telegram_id <= 0:
        raise ValidationError(f"Invalid Telegram ID: {telegram_id}")


def validate_company_name(company_name: str) -> None:
    """
    Валидирует название компании

    Args:
        company_name: Название компании

    Raises:
        ValidationError: Если название невалидное
    """
    if not company_name or not isinstance(company_name, str):
        raise ValidationError("Company name must be a non-empty string")

    if len(company_name.strip()) < 2:
        raise ValidationError("Company name must be at least 2 characters long")

    if len(company_name) > 100:
        raise ValidationError("Company name must be less than 100 characters")
