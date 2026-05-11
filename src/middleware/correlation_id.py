"""Correlation ID middleware for request tracing."""
from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import Response
from typing import Callable
import uuid
import logging

logger = logging.getLogger(__name__)


class CorrelationIdMiddleware(BaseHTTPMiddleware):
    """Middleware для добавления Correlation ID к каждому запросу."""
    
    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        """
        Обработка запроса с добавлением Correlation ID.
        
        Args:
            request: FastAPI request
            call_next: Следующий middleware/handler
            
        Returns:
            Response с Correlation ID в заголовке
        """
        # Получение или генерация Correlation ID
        correlation_id = request.headers.get("X-Correlation-ID")
        if not correlation_id:
            correlation_id = str(uuid.uuid4())
        
        # Добавление correlation_id в request.state для доступа в handlers
        request.state.correlation_id = correlation_id
        
        # Добавление в context для логирования
        logger_adapter = logging.LoggerAdapter(
            logger, 
            {"correlation_id": correlation_id}
        )
        request.state.logger = logger_adapter
        
        # Обработка запроса
        response = await call_next(request)
        
        # Добавление Correlation ID в заголовок ответа
        response.headers["X-Correlation-ID"] = correlation_id
        
        return response

