"""Authentication routes - complete version."""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from datetime import datetime, timedelta
import secrets
import hashlib

from src.db.database import get_db
from src.models import User, Company, RefreshToken
from src.models.enums import UserRole
from src.utils.password import hash_password, verify_password
from src.utils.jwt import create_access_token, create_refresh_token, decode_token
from src.api.dependencies.auth import get_current_user, get_redis_client
from .schemas import (
    UserRegister, UserLogin, TokenResponse, RefreshTokenRequest,
    ChangePasswordRequest, ResetPasswordRequest, ResetPasswordConfirm,
    UserResponse
)

router = APIRouter(prefix="/auth", tags=["auth"])


def hash_token(token: str) -> str:
    """Хеширование токена для хранения в БД."""
    return hashlib.sha256(token.encode()).hexdigest()


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
async def register(
    user_data: UserRegister,
    db: Session = Depends(get_db)
):
    """Регистрация нового пользователя."""
    # Проверка существования пользователя
    existing_user = db.query(User).filter(User.email == user_data.email).first()
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email already registered"
        )
    
    # Создание компании если указано имя
    company = None
    if user_data.company_name:
        company = db.query(Company).filter(Company.name == user_data.company_name).first()
        if not company:
            company = Company(name=user_data.company_name, is_active=True)
            db.add(company)
            db.commit()
            db.refresh(company)
    else:
        company = db.query(Company).filter(Company.name == "Default Company").first()
        if not company:
            company = Company(name="Default Company", is_active=True)
            db.add(company)
            db.commit()
            db.refresh(company)
    
    # Создание пользователя
    hashed_password = hash_password(user_data.password)
    user = User(
        email=user_data.email,
        password_hash=hashed_password,
        first_name=user_data.first_name,
        last_name=user_data.last_name,
        phone=user_data.phone,
        company_id=company.id,
        role=UserRole.USER.value,
        is_active=True,
        email_verified=False
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    
    # Создание токенов
    access_token = create_access_token({
        "user_id": user.id,
        "email": user.email,
        "role": user.role
    })
    refresh_token = create_refresh_token({"user_id": user.id})
    
    # Сохранение refresh token в БД
    token_hash = hash_token(refresh_token)
    token_id = secrets.token_urlsafe(32)
    db_refresh_token = RefreshToken(
        user_id=user.id,
        token_id=token_id,
        token_hash=token_hash,
        expires_at=datetime.utcnow() + timedelta(days=7)
    )
    db.add(db_refresh_token)
    db.commit()
    
    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        expires_in=3600,
        user={
            "id": user.id,
            "email": user.email,
            "role": user.role,
            "first_name": user.first_name,
            "last_name": user.last_name
        }
    )


@router.post("/login", response_model=TokenResponse)
async def login(
    credentials: UserLogin,
    db: Session = Depends(get_db)
):
    """Вход пользователя в систему."""
    user = db.query(User).filter(User.email == credentials.email).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password"
        )
    
    if not verify_password(user.password_hash, credentials.password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password"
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
    
    # Создание токенов
    access_token = create_access_token({
        "user_id": user.id,
        "email": user.email,
        "role": user.role
    })
    refresh_token = create_refresh_token({"user_id": user.id})
    
    # Сохранение refresh token в БД
    token_hash = hash_token(refresh_token)
    token_id = secrets.token_urlsafe(32)
    db_refresh_token = RefreshToken(
        user_id=user.id,
        token_id=token_id,
        token_hash=token_hash,
        expires_at=datetime.utcnow() + timedelta(days=7)
    )
    db.add(db_refresh_token)
    
    # Обновление last_login_at
    user.last_login_at = datetime.utcnow()
    user.login_count = (user.login_count or 0) + 1
    db.commit()
    
    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        expires_in=3600,
        user={
            "id": user.id,
            "email": user.email,
            "role": user.role,
            "first_name": user.first_name,
            "last_name": user.last_name
        }
    )


@router.post("/refresh", response_model=TokenResponse)
async def refresh_token_endpoint(
    token_data: RefreshTokenRequest,
    db: Session = Depends(get_db)
):
    """Обновление access token через refresh token."""
    refresh_token_value = token_data.refresh_token
    
    payload = decode_token(refresh_token_value)
    if not payload or payload.get("type") != "refresh":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid refresh token"
        )
    
    user_id = payload.get("user_id")
    if not user_id:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid token payload"
        )
    
    token_hash = hash_token(refresh_token_value)
    db_token = db.query(RefreshToken).filter(
        RefreshToken.token_hash == token_hash,
        RefreshToken.user_id == user_id,
        RefreshToken.is_revoked == False
    ).first()
    
    if not db_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token not found or revoked"
        )
    
    if db_token.expires_at < datetime.utcnow():
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Refresh token expired"
        )
    
    user = db.query(User).filter(User.id == user_id).first()
    if not user or not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User not found or inactive"
        )
    
    access_token = create_access_token({
        "user_id": user.id,
        "email": user.email,
        "role": user.role
    })
    
    db_token.last_used_at = datetime.utcnow()
    db.commit()
    
    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token_value,
        expires_in=3600,
        user={
            "id": user.id,
            "email": user.email,
            "role": user.role,
            "first_name": user.first_name,
            "last_name": user.last_name
        }
    )


@router.post("/logout")
async def logout(
    token_data: RefreshTokenRequest,
    db: Session = Depends(get_db),
    redis_client = Depends(get_redis_client)
):
    """Выход пользователя из системы."""
    refresh_token_value = token_data.refresh_token
    
    token_hash = hash_token(refresh_token_value)
    db_token = db.query(RefreshToken).filter(
        RefreshToken.token_hash == token_hash
    ).first()
    
    if db_token:
        db_token.is_revoked = True
        db_token.revoked_at = datetime.utcnow()
        db.commit()
    
    return {"message": "Logged out successfully"}


@router.get("/me", response_model=UserResponse)
async def get_current_user_info(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Получение информации о текущем пользователе."""
    return current_user


@router.post("/change-password")
async def change_password(
    password_data: ChangePasswordRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Смена пароля пользователя."""
    if not verify_password(current_user.password_hash, password_data.old_password):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid old password"
        )
    
    current_user.password_hash = hash_password(password_data.new_password)
    db.commit()
    
    return {"message": "Password changed successfully"}


@router.post("/reset-password")
async def request_reset_password(
    reset_data: ResetPasswordRequest,
    db: Session = Depends(get_db)
):
    """Запрос на сброс пароля."""
    user = db.query(User).filter(User.email == reset_data.email).first()
    if not user:
        return {"message": "If email exists, reset link has been sent"}
    
    reset_token = secrets.token_urlsafe(32)
    user.email_verification_token = reset_token
    user.email_verification_expires_at = datetime.utcnow() + timedelta(hours=1)
    db.commit()
    
    # TODO: Отправка email с токеном
    return {"message": "If email exists, reset link has been sent"}


@router.post("/reset-password/confirm")
async def confirm_reset_password(
    confirm_data: ResetPasswordConfirm,
    db: Session = Depends(get_db)
):
    """Подтверждение сброса пароля."""
    user = db.query(User).filter(
        User.email_verification_token == confirm_data.token,
        User.email_verification_expires_at > datetime.utcnow()
    ).first()
    
    if not user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired reset token"
        )
    
    user.password_hash = hash_password(confirm_data.new_password)
    user.email_verification_token = None
    user.email_verification_expires_at = None
    db.commit()
    
    return {"message": "Password reset successfully"}


@router.post("/verify-email/{token}")
async def verify_email(
    token: str,
    db: Session = Depends(get_db)
):
    """Верификация email пользователя."""
    user = db.query(User).filter(
        User.email_verification_token == token,
        User.email_verification_expires_at > datetime.utcnow()
    ).first()
    
    if not user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired verification token"
        )
    
    user.email_verified = True
    user.email_verification_token = None
    user.email_verification_expires_at = None
    db.commit()
    
    return {"message": "Email verified successfully"}


@router.post("/resend-verification")
async def resend_verification(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Повторная отправка email для верификации."""
    if current_user.email_verified:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email already verified"
        )
    
    verification_token = secrets.token_urlsafe(32)
    current_user.email_verification_token = verification_token
    current_user.email_verification_expires_at = datetime.utcnow() + timedelta(hours=24)
    db.commit()
    
    # TODO: Отправка email с токеном
    return {"message": "Verification email sent"}


@router.post("/link-telegram")
async def link_telegram(
    telegram_id: int,
    link_code: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Связывание Telegram аккаунта с веб-аккаунтом."""
    existing_user = db.query(User).filter(
        User.telegram_id == telegram_id,
        User.id != current_user.id
    ).first()
    
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Telegram account already linked to another user"
        )
    
    current_user.telegram_id = telegram_id
    db.commit()
    
    return {"message": "Telegram account linked successfully"}

