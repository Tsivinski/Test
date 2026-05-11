"""Pydantic schemas for authentication."""
from pydantic import BaseModel, EmailStr, Field
from typing import Optional
from datetime import datetime


class UserRegister(BaseModel):
    """Схема регистрации пользователя."""
    email: EmailStr
    password: str = Field(..., min_length=4, max_length=128)
    first_name: Optional[str] = Field(None, max_length=255)
    last_name: Optional[str] = Field(None, max_length=255)
    company_name: Optional[str] = Field(None, max_length=255)
    phone: Optional[str] = Field(None, max_length=50)


class UserLogin(BaseModel):
    """Схема входа пользователя."""
    email: EmailStr
    password: str


class TokenResponse(BaseModel):
    """Схема ответа с токенами."""
    access_token: str
    refresh_token: str
    token_type: str = "Bearer"
    expires_in: int
    user: dict


class RefreshTokenRequest(BaseModel):
    """Схема запроса обновления токена."""
    refresh_token: str


class ChangePasswordRequest(BaseModel):
    """Схема смены пароля."""
    old_password: str
    new_password: str = Field(..., min_length=4, max_length=128)


class ResetPasswordRequest(BaseModel):
    """Схема запроса сброса пароля."""
    email: EmailStr


class ResetPasswordConfirm(BaseModel):
    """Схема подтверждения сброса пароля."""
    token: str
    new_password: str = Field(..., min_length=4, max_length=128)


class UserResponse(BaseModel):
    """Схема ответа с данными пользователя."""
    id: int
    email: Optional[str]
    telegram_id: Optional[int]
    first_name: Optional[str]
    last_name: Optional[str]
    role: str
    is_active: bool
    company_id: int
    created_at: datetime
    
    class Config:
        from_attributes = True

