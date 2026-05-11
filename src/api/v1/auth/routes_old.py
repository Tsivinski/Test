"""Authentication routes."""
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
    """
    Регистрация нового пользователя.
    
    Args:
        user_data: Данные для регистрации
        db: Database session
        
    Returns:
        Токены и данные пользователя
    """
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
        # Проверка существования компании
        company = db.query(Company).filter(Company.name == user_data.company_name).first()
        if not company:
            company = Company(
                name=user_data.company_name,
                is_active=True
            )
            db.add(company)
            db.commit()
            db.refresh(company)
    else:
        # Создание дефолтной компании или использование существующей
        company = db.query(Company).filter(Company.name == "Default Company").first()
        if not company:
            company = Company(
                name="Default Company",
                is_active=True
            )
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
    """
    Вход пользователя в систему.
    
    Args:
        credentials: Email и пароль
        db: Database session
        
    Returns:
        Токены и данные пользователя
    """
    # Поиск пользователя
    user = db.query(User).filter(User.email == credentials.email).first()
    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password"
        )
    
    # Проверка пароля
    if not verify_password(user.password_hash, credentials.password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password"
        )
    
    # Проверка активности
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
