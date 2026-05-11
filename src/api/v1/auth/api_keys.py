"""API keys management routes."""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from datetime import datetime, timedelta
from typing import List
import secrets
import hashlib

from src.db.database import get_db
from src.models import User, ApiKey
from src.api.dependencies.auth import get_current_user
from src.utils.password import hash_password
from pydantic import BaseModel, Field

router = APIRouter(prefix="/api-keys", tags=["api-keys"])


class ApiKeyCreate(BaseModel):
    """Схема создания API ключа."""
    name: str = Field(..., min_length=1, max_length=255)
    description: str = Field(None, max_length=1000)
    expires_at: datetime = None
    permissions: dict = {}


class ApiKeyResponse(BaseModel):
    """Схема ответа с API ключом."""
    id: int
    key_id: str
    key_prefix: str
    name: str
    description: str
    is_active: bool
    expires_at: datetime = None
    last_used_at: datetime = None
    usage_count: int
    created_at: datetime
    
    class Config:
        from_attributes = True


class ApiKeyCreateResponse(BaseModel):
    """Схема ответа при создании API ключа (с полным ключом)."""
    id: int
    key_id: str
    api_key: str  # Полный ключ (показывается только один раз)
    key_prefix: str
    name: str
    description: str
    expires_at: datetime = None
    created_at: datetime
    message: str = "Save this API key. It will not be shown again."


def generate_api_key() -> str:
    """Генерация API ключа."""
    return f"pdf_{secrets.token_urlsafe(32)}"


def hash_api_key(key: str) -> str:
    """Хеширование API ключа для хранения в БД."""
    return hashlib.sha256(key.encode()).hexdigest()


@router.post("", response_model=ApiKeyCreateResponse, status_code=status.HTTP_201_CREATED)
async def create_api_key(
    key_data: ApiKeyCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Создание нового API ключа.
    
    Args:
        key_data: Данные для создания ключа
        current_user: Текущий пользователь
        db: Database session
        
    Returns:
        Созданный API ключ (показывается только один раз)
    """
    # Генерация ключа
    api_key = generate_api_key()
    key_hash = hash_api_key(api_key)
    key_prefix = api_key[:20] + "***"
    key_id = f"key_{secrets.token_urlsafe(16)}"
    
    # Создание записи в БД
    db_api_key = ApiKey(
        key_id=key_id,
        user_id=current_user.id,
        key_hash=key_hash,
        key_prefix=key_prefix,
        name=key_data.name,
        description=key_data.description,
        permissions=key_data.permissions or {},
        is_active=True,
        expires_at=key_data.expires_at
    )
    db.add(db_api_key)
    db.commit()
    db.refresh(db_api_key)
    
    return ApiKeyCreateResponse(
        id=db_api_key.id,
        key_id=db_api_key.key_id,
        api_key=api_key,  # Полный ключ показывается только один раз
        key_prefix=key_prefix,
        name=db_api_key.name,
        description=db_api_key.description,
        expires_at=db_api_key.expires_at,
        created_at=db_api_key.created_at
    )


@router.get("", response_model=List[ApiKeyResponse])
async def list_api_keys(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Получение списка API ключей пользователя.
    
    Args:
        current_user: Текущий пользователь
        db: Database session
        
    Returns:
        Список API ключей
    """
    api_keys = db.query(ApiKey).filter(
        ApiKey.user_id == current_user.id
    ).order_by(ApiKey.created_at.desc()).all()
    
    return api_keys


@router.delete("/{key_id}")
async def revoke_api_key(
    key_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Отзыв API ключа.
    
    Args:
        key_id: ID ключа для отзыва
        current_user: Текущий пользователь
        db: Database session
        
    Returns:
        Сообщение об успешном отзыве
    """
    api_key = db.query(ApiKey).filter(
        ApiKey.key_id == key_id,
        ApiKey.user_id == current_user.id
    ).first()
    
    if not api_key:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="API key not found"
        )
    
    api_key.is_active = False
    api_key.revoked_at = datetime.utcnow()
    api_key.revoked_by = current_user.id
    db.commit()
    
    return {"message": "API key revoked successfully"}


@router.get("/{key_id}", response_model=ApiKeyResponse)
async def get_api_key(
    key_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Получение информации об API ключе.
    
    Args:
        key_id: ID ключа
        current_user: Текущий пользователь
        db: Database session
        
    Returns:
        Информация об API ключе
    """
    api_key = db.query(ApiKey).filter(
        ApiKey.key_id == key_id,
        ApiKey.user_id == current_user.id
    ).first()
    
    if not api_key:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="API key not found"
        )
    
    return api_key

