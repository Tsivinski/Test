"""JWT token utilities."""
from datetime import datetime, timedelta
from typing import Optional, Dict, Any
from jose import JWTError, jwt
import secrets
import logging

from src.core.config import settings

logger = logging.getLogger(__name__)

SECRET_KEY = settings.SECRET_KEY if settings.SECRET_KEY != "change-me-in-production" else secrets.token_urlsafe(32)
ALGORITHM = settings.ALGORITHM
ACCESS_TOKEN_EXPIRE_MINUTES = settings.ACCESS_TOKEN_EXPIRE_MINUTES
REFRESH_TOKEN_EXPIRE_DAYS = 7


def create_access_token(
    data: Dict[str, Any], 
    expires_delta: Optional[timedelta] = None
) -> str:
    """
    Создание Access Token.
    
    Args:
        data: Данные для включения в токен (user_id, email, role и т.д.)
        expires_delta: Время жизни токена (опционально)
        
    Returns:
        Закодированный JWT токен
    """
    to_encode = data.copy()
    
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    
    to_encode.update({
        "exp": expire,
        "iat": datetime.utcnow(),
        "type": "access"
    })
    
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt


def create_refresh_token(data: Dict[str, Any]) -> str:
    """
    Создание Refresh Token.
    
    Args:
        data: Данные для включения в токен (user_id)
        
    Returns:
        Закодированный JWT refresh токен
    """
    to_encode = data.copy()
    expire = datetime.utcnow() + timedelta(days=REFRESH_TOKEN_EXPIRE_DAYS)
    
    to_encode.update({
        "exp": expire,
        "iat": datetime.utcnow(),
        "type": "refresh"
    })
    
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt


def decode_token(token: str) -> Optional[Dict[str, Any]]:
    """
    Декодирование токена.
    
    Args:
        token: JWT токен
        
    Returns:
        Payload токена или None если токен невалидный
    """
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        return payload
    except JWTError as e:
        logger.debug(f"JWT decode error: {e}")
        return None
    except Exception as e:
        logger.error(f"Unexpected error decoding token: {e}")
        return None


def verify_token(token: str, token_type: str = "access") -> bool:
    """
    Проверка токена.
    
    Args:
        token: JWT токен
        token_type: Тип токена ("access" или "refresh")
        
    Returns:
        True если токен валидный и правильного типа
    """
    payload = decode_token(token)
    if not payload:
        return False
    
    if payload.get("type") != token_type:
        return False
    
    return True


def get_token_expiry(token: str) -> Optional[datetime]:
    """
    Получение времени истечения токена.
    
    Args:
        token: JWT токен
        
    Returns:
        Время истечения или None
    """
    payload = decode_token(token)
    if not payload:
        return None
    
    exp = payload.get("exp")
    if exp:
        return datetime.utcfromtimestamp(exp)
    return None

