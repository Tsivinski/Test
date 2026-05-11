"""
Централизованный обработчик ошибок для Flask приложения
"""

import logging
import traceback
from typing import Any, Dict, Optional

from flask import jsonify, request
from werkzeug.exceptions import HTTPException

from ..utils.exception_handlers import (
    AuthenticationError,
    DatabaseError,
    FileProcessingError,
    MLModelError,
    PDFCheckAuthError,
    ValidationError,
)

logger = logging.getLogger(__name__)


class ErrorHandler:
    """Централизованный обработчик ошибок"""

    @staticmethod
    def handle_validation_error(error: ValidationError) -> tuple:
        """Обработка ошибок валидации"""
        logger.warning(f"Validation error: {str(error)}")
        return (
            jsonify(
                {
                    "error": "Validation Error",
                    "message": str(error),
                    "type": "validation_error",
                }
            ),
            400,
        )

    @staticmethod
    def handle_authentication_error(error: AuthenticationError) -> tuple:
        """Обработка ошибок аутентификации"""
        logger.warning(f"Authentication error: {str(error)}")
        return (
            jsonify(
                {
                    "error": "Authentication Error",
                    "message": "Authentication failed",
                    "type": "auth_error",
                }
            ),
            401,
        )

    @staticmethod
    def handle_database_error(error: DatabaseError) -> tuple:
        """Обработка ошибок базы данных"""
        logger.error(f"Database error: {str(error)}")
        return (
            jsonify(
                {
                    "error": "Database Error",
                    "message": "Database operation failed",
                    "type": "database_error",
                }
            ),
            500,
        )

    @staticmethod
    def handle_file_processing_error(error: FileProcessingError) -> tuple:
        """Обработка ошибок обработки файлов"""
        logger.error(f"File processing error: {str(error)}")
        return (
            jsonify(
                {
                    "error": "File Processing Error",
                    "message": str(error),
                    "type": "file_error",
                }
            ),
            400,
        )

    @staticmethod
    def handle_ml_error(error: MLModelError) -> tuple:
        """Обработка ошибок ML модели"""
        logger.error(f"ML model error: {str(error)}")
        return (
            jsonify(
                {
                    "error": "ML Model Error",
                    "message": "Machine learning operation failed",
                    "type": "ml_error",
                }
            ),
            500,
        )

    @staticmethod
    def handle_http_error(error: HTTPException) -> tuple:
        """Обработка HTTP ошибок"""
        logger.warning(f"HTTP error {error.code}: {str(error)}")
        return (
            jsonify(
                {
                    "error": error.name,
                    "message": str(error.description),
                    "type": "http_error",
                }
            ),
            error.code,
        )

    @staticmethod
    def handle_generic_error(error: Exception) -> tuple:
        """Обработка общих ошибок"""
        error_id = id(error)
        logger.error(f"Unexpected error {error_id}: {str(error)}")
        logger.error(f"Traceback: {traceback.format_exc()}")

        return (
            jsonify(
                {
                    "error": "Internal Server Error",
                    "message": "An unexpected error occurred",
                    "type": "internal_error",
                    "error_id": str(error_id),
                }
            ),
            500,
        )

    @staticmethod
    def get_error_context() -> Dict[str, Any]:
        """Получение контекста ошибки для логирования"""
        return {
            "endpoint": request.endpoint,
            "method": request.method,
            "url": request.url,
            "remote_addr": request.remote_addr,
            "user_agent": request.headers.get("User-Agent"),
            "timestamp": request.environ.get("REQUEST_TIME"),
        }


def register_error_handlers(app):
    """Регистрация обработчиков ошибок в Flask приложении"""

    @app.errorhandler(ValidationError)
    def handle_validation_error(error):
        return ErrorHandler.handle_validation_error(error)

    @app.errorhandler(AuthenticationError)
    def handle_authentication_error(error):
        return ErrorHandler.handle_authentication_error(error)

    @app.errorhandler(DatabaseError)
    def handle_database_error(error):
        return ErrorHandler.handle_database_error(error)

    @app.errorhandler(FileProcessingError)
    def handle_file_processing_error(error):
        return ErrorHandler.handle_file_processing_error(error)

    @app.errorhandler(MLModelError)
    def handle_ml_error(error):
        return ErrorHandler.handle_ml_error(error)

    @app.errorhandler(HTTPException)
    def handle_http_error(error):
        return ErrorHandler.handle_http_error(error)

    @app.errorhandler(Exception)
    def handle_generic_error(error):
        # Логируем контекст ошибки
        context = ErrorHandler.get_error_context()
        logger.error(f"Error context: {context}")

        return ErrorHandler.handle_generic_error(error)


def create_error_response(
    message: str,
    error_type: str,
    status_code: int = 500,
    details: Optional[Dict[str, Any]] = None,
) -> tuple:
    """
    Создание стандартизированного ответа об ошибке

    Args:
        message: Сообщение об ошибке
        error_type: Тип ошибки
        status_code: HTTP статус код
        details: Дополнительные детали

    Returns:
        Кортеж (response, status_code)
    """
    response_data = {"error": error_type, "message": message, "type": error_type}

    if details:
        response_data["details"] = details

    return jsonify(response_data), status_code
