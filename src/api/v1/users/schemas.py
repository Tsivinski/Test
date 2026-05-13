"""Pydantic schemas for users."""
from pydantic import BaseModel, EmailStr, Field
from typing import Optional
from datetime import datetime


class UserBase(BaseModel):
    """Базовая схема пользователя."""
    
    email: Optional[EmailStr] = None
    first_name: Optional[str] = Field(None, max_length=255)
    last_name: Optional[str] = Field(None, max_length=255)
    phone: Optional[str] = Field(None, max_length=50)


class UserUpdate(BaseModel):
    """Схема обновления пользователя."""
    
    first_name: Optional[str] = Field(None, max_length=255)
    last_name: Optional[str] = Field(None, max_length=255)
    phone: Optional[str] = Field(None, max_length=50)
    notification_settings: Optional[dict] = None
    role: Optional[str] = Field(None, max_length=20)
    telegram_id: Optional[int] = None


class UserCreate(BaseModel):
    """Создание пользователя администратором."""

    email: EmailStr
    password: str = Field(..., min_length=4, max_length=128)
    first_name: Optional[str] = Field(None, max_length=255)
    last_name: Optional[str] = Field(None, max_length=255)
    phone: Optional[str] = Field(None, max_length=50)
    company_id: int
    role: str = Field(default="user", max_length=20)
    telegram_id: Optional[int] = None


class UserResponse(BaseModel):
    """Схема ответа с пользователем."""
    
    id: int
    email: Optional[str]
    telegram_id: Optional[int]
    first_name: Optional[str]
    last_name: Optional[str]
    phone: Optional[str]
    role: str
    is_active: bool
    is_blocked: bool
    email_verified: bool
    company_id: int
    notification_settings: Optional[dict]
    last_login_at: Optional[datetime]
    login_count: Optional[int]
    created_at: datetime
    
    class Config:
        from_attributes = True


class UserListResponse(BaseModel):
    """Схема списка пользователей."""
    
    id: int
    email: Optional[str]
    first_name: Optional[str]
    last_name: Optional[str]
    telegram_id: Optional[int] = None
    role: str
    is_active: bool
    company_id: int
    created_at: datetime
    
    class Config:
        from_attributes = True


class UserAdminUpdate(UserUpdate):
    """Схема обновления пользователя администратором."""

    email: Optional[EmailStr] = None
    is_active: Optional[bool] = None
    is_blocked: Optional[bool] = None
    company_id: Optional[int] = None

