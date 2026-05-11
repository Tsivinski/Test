"""Settings API routes."""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List

from src.db.database import get_db
from src.models import User, AiSettings, SystemSettings, RateLimitingSettings, BatchProcessingSettings
from src.api.dependencies.auth import get_current_user
from src.api.dependencies.rbac import require_admin
from src.api.exceptions import NotFoundError
from .schemas import (
    AiSettingsResponse, AiSettingsUpdate,
    SystemSettingsResponse, SystemSettingsUpdate,
    RateLimitingSettingsResponse, RateLimitingSettingsUpdate,
    BatchProcessingSettingsResponse, BatchProcessingSettingsUpdate
)

router = APIRouter(prefix="/settings", tags=["settings"])


# AI Settings
@router.get("/ai", response_model=List[AiSettingsResponse])
async def get_ai_settings(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Получение всех настроек AI.
    
    Args:
        current_user: Текущий пользователь
        db: Database session
        
    Returns:
        Список настроек AI
    """
    settings = db.query(AiSettings).all()
    return settings


@router.get("/ai/{category}", response_model=AiSettingsResponse)
async def get_ai_settings_by_category(
    category: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Получение настроек AI по категории.
    
    Args:
        category: Категория настроек
        current_user: Текущий пользователь
        db: Database session
        
    Returns:
        Настройки AI для категории
    """
    settings = db.query(AiSettings).filter(
        AiSettings.category == category
    ).first()
    
    if not settings:
        raise NotFoundError("AI Settings", category)
    
    return settings


@router.put("/ai/{category}", response_model=AiSettingsResponse)
async def update_ai_settings(
    category: str,
    settings_data: AiSettingsUpdate,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db)
):
    """
    Обновление настроек AI (только для админов).
    
    Args:
        category: Категория настроек
        settings_data: Данные для обновления
        current_user: Текущий пользователь (admin)
        db: Database session
        
    Returns:
        Обновленные настройки
    """
    settings = db.query(AiSettings).filter(
        AiSettings.category == category
    ).first()
    
    if not settings:
        # Создание новых настроек
        settings = AiSettings(
            category=category,
            settings=settings_data.settings,
            version=1
        )
        db.add(settings)
    else:
        # Обновление существующих
        settings.settings = settings_data.settings
        settings.version += 1
    
    db.commit()
    db.refresh(settings)
    
    return settings


# System Settings
@router.get("/system", response_model=List[SystemSettingsResponse])
async def get_system_settings(
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db)
):
    """
    Получение всех системных настроек (только для админов).
    
    Args:
        current_user: Текущий пользователь (admin)
        db: Database session
        
    Returns:
        Список системных настроек
    """
    settings = db.query(SystemSettings).all()
    return settings


@router.put("/system/{setting_key}", response_model=SystemSettingsResponse)
async def update_system_setting(
    setting_key: str,
    setting_data: SystemSettingsUpdate,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db)
):
    """
    Обновление системной настройки (только для админов).
    
    Args:
        setting_key: Ключ настройки
        setting_data: Данные для обновления
        current_user: Текущий пользователь (admin)
        db: Database session
        
    Returns:
        Обновленная настройка
    """
    setting = db.query(SystemSettings).filter(
        SystemSettings.setting_key == setting_key
    ).first()
    
    if not setting:
        # Создание новой настройки
        setting = SystemSettings(
            setting_key=setting_key,
            setting_value=setting_data.setting_value,
            description=setting_data.description
        )
        db.add(setting)
    else:
        # Обновление существующей
        setting.setting_value = setting_data.setting_value
        if setting_data.description:
            setting.description = setting_data.description
    
    db.commit()
    db.refresh(setting)
    
    return setting


# Rate Limiting Settings
@router.get("/rate-limiting", response_model=List[RateLimitingSettingsResponse])
async def get_rate_limiting_settings(
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db)
):
    """
    Получение всех настроек rate limiting (только для админов).
    
    Args:
        current_user: Текущий пользователь (admin)
        db: Database session
        
    Returns:
        Список настроек rate limiting
    """
    settings = db.query(RateLimitingSettings).all()
    return settings


@router.put("/rate-limiting/{role}/{operation}", response_model=RateLimitingSettingsResponse)
async def update_rate_limiting_setting(
    role: str,
    operation: str,
    setting_data: RateLimitingSettingsUpdate,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db)
):
    """
    Обновление настроек rate limiting (только для админов).
    
    Args:
        role: Роль пользователя
        operation: Операция
        setting_data: Данные для обновления
        current_user: Текущий пользователь (admin)
        db: Database session
        
    Returns:
        Обновленные настройки
    """
    setting = db.query(RateLimitingSettings).filter(
        RateLimitingSettings.role == role,
        RateLimitingSettings.operation == operation
    ).first()
    
    if not setting:
        # Создание новой настройки
        setting = RateLimitingSettings(
            role=role,
            operation=operation,
            limit_value=setting_data.limit_value,
            window_seconds=setting_data.window_seconds
        )
        db.add(setting)
    else:
        # Обновление существующей
        setting.limit_value = setting_data.limit_value
        setting.window_seconds = setting_data.window_seconds
    
    db.commit()
    db.refresh(setting)
    
    return setting


# Batch Processing Settings
@router.get("/batch-processing", response_model=BatchProcessingSettingsResponse)
async def get_batch_processing_settings(
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db)
):
    """
    Получение настроек batch processing (только для админов).
    
    Args:
        current_user: Текущий пользователь (admin)
        db: Database session
        
    Returns:
        Настройки batch processing
    """
    settings = db.query(BatchProcessingSettings).first()
    
    if not settings:
        raise NotFoundError("Batch Processing Settings", None)
    
    return settings


@router.put("/batch-processing", response_model=BatchProcessingSettingsResponse)
async def update_batch_processing_settings(
    settings_data: BatchProcessingSettingsUpdate,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db)
):
    """
    Обновление настроек batch processing (только для админов).
    
    Args:
        settings_data: Данные для обновления
        current_user: Текущий пользователь (admin)
        db: Database session
        
    Returns:
        Обновленные настройки
    """
    settings = db.query(BatchProcessingSettings).first()
    
    if not settings:
        # Создание настроек по умолчанию
        settings = BatchProcessingSettings(
            enabled=True,
            batch_size=10,
            max_concurrent_batches=3,
            priority_threshold=5,
            retry_attempts=3,
            retry_delay_seconds=60,
            timeout_seconds=300
        )
        db.add(settings)
    
    # Обновление полей
    update_data = settings_data.dict(exclude_unset=True)
    for field, value in update_data.items():
        setattr(settings, field, value)
    
    db.commit()
    db.refresh(settings)
    
    return settings

