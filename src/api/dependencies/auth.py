"""Authentication dependencies."""
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session
from typing import Optional

from src.db.database import get_db
from src.models import User
from src.utils.jwt import decode_token, verify_token
from src.utils.redis_client import RedisClient
from typing import Optional

security = HTTPBearer()


def get_redis_client() -> Optional[RedisClient]:
    """Получить Redis клиент."""
    try:
        return RedisClient()
    except Exception:
        # Если Redis недоступен, возвращаем None
        return None


async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db),
    redis_client: Optional[RedisClient] = Depends(get_redis_client)
) -> User:
    """
    Dependency для получения текущего пользователя из JWT токена.
    
    Args:
        credentials: HTTP Bearer credentials
        db: Database session
        redis_client: Redis client для проверки blacklist
        
    Returns:
        User объект
        
    Raises:
        HTTPException: Если токен невалидный или пользователь не найден
    """
    token = credentials.credentials
    
    # Проверка blacklist в Redis
    if redis_client:
        try:
            blacklisted = redis_client.get(f"blacklist:{token}")
            if blacklisted:
                raise HTTPException(
                    status_code=status.HTTP_401_UNAUTHORIZED,
                    detail="Token has been revoked"
                )
        except Exception:
            # Если Redis недоступен, продолжаем без blacklist
            pass
    
    # Декодирование токена
    payload = decode_token(token)
    if not payload or payload.get("type") != "access":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired token"
        )
    
    # Получение пользователя
    user_id = payload.get("user_id")
    if not user_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token payload"
        )
    
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found"
        )
    
    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account is inactive"
        )
    
    if user.is_blocked:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="User account is blocked"
        )
    
    return user


async def get_current_user_optional(
    credentials: Optional[HTTPAuthorizationCredentials] = Depends(HTTPBearer(auto_error=False)),
    db: Session = Depends(get_db),
    redis_client: Optional[RedisClient] = Depends(get_redis_client)
) -> Optional[User]:
    """
    Dependency для получения текущего пользователя (опционально).
    
    Используется для endpoints, которые работают как с авторизованными,
    так и с неавторизованными пользователями.
    
    Returns:
        User объект или None
    """
    if not credentials:
        return None
    
    try:
        return await get_current_user(credentials, db, redis_client)
    except HTTPException:
        return None

