"""API exceptions."""
from fastapi import HTTPException, status
from typing import Optional, Dict, Any


class APIError(HTTPException):
    """Базовый класс для API ошибок."""
    
    def __init__(
        self, 
        status_code: int, 
        error_code: str, 
        message: str, 
        details: Optional[Dict[str, Any]] = None
    ):
        super().__init__(
            status_code=status_code,
            detail={
                "error_code": error_code,
                "message": message,
                "details": details or {}
            }
        )


class ValidationError(APIError):
    """Ошибка валидации данных."""
    
    def __init__(self, message: str, details: Optional[Dict[str, Any]] = None):
        super().__init__(
            status.HTTP_400_BAD_REQUEST, 
            "VALIDATION_ERROR", 
            message, 
            details
        )


class AuthenticationError(APIError):
    """Ошибка аутентификации."""
    
    def __init__(self, message: str = "Authentication required"):
        super().__init__(
            status.HTTP_401_UNAUTHORIZED, 
            "AUTHENTICATION_ERROR", 
            message
        )


class AuthorizationError(APIError):
    """Ошибка авторизации."""
    
    def __init__(self, message: str = "Access denied"):
        super().__init__(
            status.HTTP_403_FORBIDDEN, 
            "AUTHORIZATION_ERROR", 
            message
        )


class NotFoundError(APIError):
    """Ресурс не найден."""
    
    def __init__(self, resource: str, resource_id: Any = None):
        message = f"{resource} not found"
        if resource_id:
            message += f" (id: {resource_id})"
        super().__init__(
            status.HTTP_404_NOT_FOUND, 
            "NOT_FOUND", 
            message
        )


class ConflictError(APIError):
    """Конфликт данных."""
    
    def __init__(self, message: str, details: Optional[Dict[str, Any]] = None):
        super().__init__(
            status.HTTP_409_CONFLICT, 
            "CONFLICT", 
            message, 
            details
        )


class RateLimitError(APIError):
    """Превышен лимит запросов."""
    
    def __init__(self, message: str = "Rate limit exceeded"):
        super().__init__(
            status.HTTP_429_TOO_MANY_REQUESTS, 
            "RATE_LIMIT_EXCEEDED", 
            message
        )


class InternalServerError(APIError):
    """Внутренняя ошибка сервера."""
    
    def __init__(self, message: str = "Internal server error"):
        super().__init__(
            status.HTTP_500_INTERNAL_SERVER_ERROR, 
            "INTERNAL_ERROR", 
            message
        )


class ServiceUnavailableError(APIError):
    """Сервис недоступен."""
    
    def __init__(self, message: str = "Service temporarily unavailable"):
        super().__init__(
            status.HTTP_503_SERVICE_UNAVAILABLE, 
            "SERVICE_UNAVAILABLE", 
            message
        )

