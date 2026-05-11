"""API key authentication dependency."""
from fastapi import Depends, HTTPException, status, Header
from sqlalchemy.orm import Session
from typing import Optional
from datetime import datetime

from src.db.database import get_db
from src.models import User, ApiKey
from src.utils.password import hash_password
import hashlib


def hash_api_key(key: str) -> str:
    """Хеширование API ключа."""
    return hashlib.sha256(key.encode()).hexdigest()


async def get_user_from_api_key(
    x_api_key: Optional[str] = Header(None, alias="X-API-Key"),
    db: Session = Depends(get_db)
) -> Optional[User]:
    """
    Dependency для получения пользователя из API ключа.
    
    Args:
        x_api_key: API ключ из заголовка X-API-Key
        db: Database session
        
    Returns:
        User объект или None
    """
    if not x_api_key:
        return None
    
    # Хеширование ключа для поиска в БД
    key_hash = hash_api_key(x_api_key)
    
    # Поиск ключа в БД
    api_key = db.query(ApiKey).filter(
        ApiKey.key_hash == key_hash,
        ApiKey.is_active == True
    ).first()
    
    if not api_key:
        return None
    
    # Проверка срока действия
    if api_key.expires_at and api_key.expires_at < datetime.utcnow():
        return None
    
    # Получение пользователя
    user = db.query(User).filter(User.id == api_key.user_id).first()
    if not user or not user.is_active or user.is_blocked:
        return None
    
    # Обновление статистики использования
    api_key.last_used_at = datetime.utcnow()
    api_key.usage_count = (api_key.usage_count or 0) + 1
    db.commit()
    
    return user


async def get_current_user_api_key(
    x_api_key: Optional[str] = Header(None, alias="X-API-Key"),
    db: Session = Depends(get_db)
) -> User:
    """
    Dependency для получения пользователя из API ключа (обязательный).
    
    Raises:
        HTTPException: Если API ключ не предоставлен или невалидный
    """
    if not x_api_key:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="API key required"
        )
    
    user = await get_user_from_api_key(x_api_key, db)
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired API key"
        )
    
    return user

