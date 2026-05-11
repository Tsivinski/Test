"""Pydantic schemas for settings."""
from pydantic import BaseModel, Field
from typing import Optional, Dict, Any
from datetime import datetime


class AiSettingsResponse(BaseModel):
    """Схема ответа с настройками AI."""
    
    id: int
    category: str
    settings: Dict[str, Any]
    version: int
    created_at: datetime
    updated_at: Optional[datetime]
    
    class Config:
        from_attributes = True


class AiSettingsUpdate(BaseModel):
    """Схема обновления настроек AI."""
    
    settings: Dict[str, Any]


class SystemSettingsResponse(BaseModel):
    """Схема ответа с системными настройками."""
    
    id: int
    setting_key: str
    setting_value: Any
    description: Optional[str]
    created_at: datetime
    updated_at: Optional[datetime]
    
    class Config:
        from_attributes = True


class SystemSettingsUpdate(BaseModel):
    """Схема обновления системных настроек."""
    
    setting_value: Any
    description: Optional[str] = None


class RateLimitingSettingsResponse(BaseModel):
    """Схема ответа с настройками rate limiting."""
    
    id: int
    role: str
    operation: str
    limit_value: int
    window_seconds: int
    created_at: datetime
    updated_at: Optional[datetime]
    
    class Config:
        from_attributes = True


class RateLimitingSettingsUpdate(BaseModel):
    """Схема обновления настроек rate limiting."""
    
    limit_value: int = Field(..., ge=1)
    window_seconds: int = Field(..., ge=1)


class BatchProcessingSettingsResponse(BaseModel):
    """Схема ответа с настройками batch processing."""
    
    id: int
    enabled: bool
    batch_size: int
    max_concurrent_batches: int
    priority_threshold: int
    retry_attempts: int
    retry_delay_seconds: int
    timeout_seconds: int
    created_at: datetime
    updated_at: Optional[datetime]
    
    class Config:
        from_attributes = True


class BatchProcessingSettingsUpdate(BaseModel):
    """Схема обновления настроек batch processing."""
    
    enabled: Optional[bool] = None
    batch_size: Optional[int] = Field(None, ge=1, le=100)
    max_concurrent_batches: Optional[int] = Field(None, ge=1)
    priority_threshold: Optional[int] = Field(None, ge=0)
    retry_attempts: Optional[int] = Field(None, ge=0)
    retry_delay_seconds: Optional[int] = Field(None, ge=1)
    timeout_seconds: Optional[int] = Field(None, ge=60)

