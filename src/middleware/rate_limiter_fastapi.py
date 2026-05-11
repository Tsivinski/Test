"""Rate limiting middleware for FastAPI."""
from fastapi import Request, HTTPException, status
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import Response
from typing import Callable
import time
import logging

from src.utils.redis_client import RedisClient
from src.models import RateLimitingSettings
from src.db.database import SessionLocal

logger = logging.getLogger(__name__)


class RateLimitMiddleware(BaseHTTPMiddleware):
    """Middleware для rate limiting."""
    
    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        """
        Обработка запроса с проверкой rate limits.
        
        Args:
            request: FastAPI request
            call_next: Следующий middleware/handler
            
        Returns:
            Response
        """
        # Получение пользователя из request.state (если есть)
        user = getattr(request.state, "user", None)
        role = user.role if user else "anonymous"
        
        # Получение операции из пути
        operation = self._get_operation_from_path(request.url.path)
        
        # Получение лимитов
        limits = await self._get_rate_limits(role, operation)
        
        if limits:
            # Проверка лимитов
            client_id = self._get_client_id(request, user)
            key = f"rate_limit:{role}:{operation}:{client_id}"
            
            # Использование Redis если доступен
            redis_client = None
            try:
                redis_client = RedisClient()
                if redis_client.is_connected:
                    current = redis_client.incr(key)
                    if current == 1:
                        redis_client.expire(key, limits["window_seconds"])
                    
                    if current > limits["limit_value"]:
                        raise HTTPException(
                            status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                            detail=f"Rate limit exceeded. Maximum {limits['limit_value']} requests per {limits['window_seconds']} seconds"
                        )
            except Exception as e:
                logger.warning(f"Rate limiting fallback to in-memory: {e}")
                # Fallback к in-memory rate limiting
                if not hasattr(self, "_in_memory_limits"):
                    self._in_memory_limits = {}
                
                now = time.time()
                if key not in self._in_memory_limits:
                    self._in_memory_limits[key] = []
                
                # Очистка старых записей
                self._in_memory_limits[key] = [
                    req_time for req_time in self._in_memory_limits[key]
                    if now - req_time < limits["window_seconds"]
                ]
                
                if len(self._in_memory_limits[key]) >= limits["limit_value"]:
                    raise HTTPException(
                        status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                        detail=f"Rate limit exceeded"
                    )
                
                self._in_memory_limits[key].append(now)
        
        response = await call_next(request)
        return response
    
    def _get_operation_from_path(self, path: str) -> str:
        """Определение операции из пути."""
        if "/auth/login" in path or "/auth/register" in path:
            return "auth"
        elif "/documents" in path:
            return "document_upload"
        elif "/api" in path:
            return "api_calls"
        else:
            return "general"
    
    def _get_client_id(self, request: Request, user) -> str:
        """Получение идентификатора клиента."""
        if user:
            return f"user:{user.id}"
        return f"ip:{request.client.host}"
    
    async def _get_rate_limits(self, role: str, operation: str) -> dict:
        """Получение лимитов из БД."""
        try:
            db = SessionLocal()
            try:
                setting = db.query(RateLimitingSettings).filter(
                    RateLimitingSettings.role == role,
                    RateLimitingSettings.operation == operation
                ).first()
                
                if setting:
                    return {
                        "limit_value": setting.limit_value,
                        "window_seconds": setting.window_seconds
                    }
            finally:
                db.close()
        except Exception as e:
            logger.error(f"Error getting rate limits: {e}")
        
        # Дефолтные лимиты
        default_limits = {
            "user": {"limit_value": 20, "window_seconds": 3600},
            "vip": {"limit_value": 100, "window_seconds": 3600},
            "admin": {"limit_value": 500, "window_seconds": 3600},
            "anonymous": {"limit_value": 10, "window_seconds": 3600}
        }
        
        return default_limits.get(role, default_limits["anonymous"])

