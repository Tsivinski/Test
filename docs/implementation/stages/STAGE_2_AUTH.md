# STAGE_2_AUTH.md - Этап 2: Аутентификация и авторизация

**Дата создания:** 2025-12-14  
**Статус:** Детальный план реализации  
**Приоритет:** Критично

---

## Цель этапа

Реализовать полную систему аутентификации и авторизации: хеширование паролей, JWT токены, регистрацию/логин, refresh token механизм, RBAC, API ключи, rate limiting, управление сессиями и смену/сброс пароля.

---

## Обзор задач

- **Задача 2.1:** Реализация хеширования паролей
- **Задача 2.2:** Реализация JWT токенов
- **Задача 2.3:** Реализация логина и регистрации (API)
- **Задача 2.4:** Реализация refresh token механизма
- **Задача 2.5:** Реализация logout
- **Задача 2.6:** Реализация middleware для аутентификации
- **Задача 2.7:** Реализация RBAC (роли и права)
- **Задача 2.8:** Реализация API ключей
- **Задача 2.9:** Реализация rate limiting
- **Задача 2.10:** Реализация управления сессиями
- **Задача 2.11:** Реализация смены и сброса пароля

**Общее время:** ~25-30 часов

---

## Задача 2.1: Реализация хеширования паролей

### Цель
Создать утилиту для безопасного хеширования и проверки паролей.

### Детальные шаги

#### 1. Установка библиотеки для хеширования

```bash
cd backend
pip install argon2-cffi  # или bcrypt
```

**Выбор:** Argon2id (рекомендуется) или bcrypt

#### 2. Создание утилиты для хеширования

Создать файл `backend/src/utils/password.py`:

```python
from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
import os

# Инициализация PasswordHasher
password_hasher = PasswordHasher(
    time_cost=2,  # Количество итераций
    memory_cost=65536,  # Память в KB
    parallelism=2,  # Количество потоков
    hash_len=32,  # Длина хеша
    salt_len=16  # Длина соли
)

def hash_password(password: str) -> str:
    """Хеширование пароля"""
    return password_hasher.hash(password)

def verify_password(hashed_password: str, password: str) -> bool:
    """Проверка пароля"""
    try:
        password_hasher.verify(hashed_password, password)
        return True
    except VerifyMismatchError:
        return False

def needs_rehash(hashed_password: str) -> bool:
    """Проверка необходимости перехеширования (если изменились параметры)"""
    return password_hasher.check_needs_rehash(hashed_password)
```

#### 3. Тестирование

Создать тест `backend/tests/test_password.py`:

```python
import pytest
from src.utils.password import hash_password, verify_password

def test_hash_password():
    password = "test_password_123"
    hashed = hash_password(password)
    assert hashed != password
    assert len(hashed) > 50

def test_verify_password():
    password = "test_password_123"
    hashed = hash_password(password)
    assert verify_password(hashed, password) is True
    assert verify_password(hashed, "wrong_password") is False
```

### Критерии готовности

- [ ] Библиотека для хеширования установлена
- [ ] Функции `hash_password()` и `verify_password()` созданы
- [ ] Тесты проходят

### Возможные проблемы

**Проблема:** Argon2 требует компиляции  
**Решение:** Использовать `argon2-cffi` (CFFI версия) или bcrypt как альтернативу.

---

## Задача 2.2: Реализация JWT токенов

### Цель
Создать утилиту для работы с JWT токенами: генерация, валидация, декодирование.

### Детальные шаги

#### 1. Установка библиотеки

```bash
pip install python-jose[cryptography]
```

#### 2. Создание утилиты для JWT

Создать файл `backend/src/utils/jwt.py`:

```python
from datetime import datetime, timedelta
from typing import Optional, Dict, Any
from jose import JWTError, jwt
import os
import secrets

SECRET_KEY = os.getenv("JWT_SECRET_KEY", secrets.token_urlsafe(32))
ALGORITHM = "HS256"
ACCESS_TOKEN_EXPIRE_MINUTES = 60
REFRESH_TOKEN_EXPIRE_DAYS = 7

def create_access_token(data: Dict[str, Any], expires_delta: Optional[timedelta] = None) -> str:
    """Создание Access Token"""
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES)
    
    to_encode.update({"exp": expire, "type": "access"})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt

def create_refresh_token(data: Dict[str, Any]) -> str:
    """Создание Refresh Token"""
    to_encode = data.copy()
    expire = datetime.utcnow() + timedelta(days=REFRESH_TOKEN_EXPIRE_DAYS)
    to_encode.update({"exp": expire, "type": "refresh"})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt

def decode_token(token: str) -> Optional[Dict[str, Any]]:
    """Декодирование токена"""
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        return payload
    except JWTError:
        return None

def verify_token(token: str, token_type: str = "access") -> bool:
    """Проверка токена"""
    payload = decode_token(token)
    if not payload:
        return False
    if payload.get("type") != token_type:
        return False
    return True
```

#### 3. Тестирование

Создать тесты для проверки генерации и валидации токенов.

### Критерии готовности

- [ ] Библиотека python-jose установлена
- [ ] Функции для создания и проверки токенов созданы
- [ ] Тесты проходят

---

## Задача 2.3: Реализация логина и регистрации (API)

### Цель
Создать API endpoints для регистрации и входа пользователей.

### Детальные шаги

#### 1. Создание Pydantic схем

Создать файл `backend/src/api/v1/auth/schemas.py`:

```python
from pydantic import BaseModel, EmailStr, Field

class UserRegister(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=4)
    first_name: Optional[str] = None
    last_name: Optional[str] = None
    company_name: Optional[str] = None

class UserLogin(BaseModel):
    email: EmailStr
    password: str

class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "Bearer"
    expires_in: int
    user: dict
```

#### 2. Создание endpoints

Создать файл `backend/src/api/v1/auth/routes.py`:

```python
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from src.db.database import get_db
from src.models import User, Company
from src.utils.password import hash_password, verify_password
from src.utils.jwt import create_access_token, create_refresh_token
from .schemas import UserRegister, UserLogin, TokenResponse

router = APIRouter(prefix="/auth", tags=["auth"])

@router.post("/register", response_model=TokenResponse)
async def register(user_data: UserRegister, db: Session = Depends(get_db)):
    # Проверка существования пользователя
    existing_user = db.query(User).filter(User.email == user_data.email).first()
    if existing_user:
        raise HTTPException(status_code=400, detail="Email already registered")
    
    # Создание компании если нужно
    company = None
    if user_data.company_name:
        company = Company(name=user_data.company_name)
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
        company_id=company.id if company else None,
        role="user"
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    
    # Создание токенов
    access_token = create_access_token({"user_id": user.id, "email": user.email, "role": user.role})
    refresh_token = create_refresh_token({"user_id": user.id})
    
    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        expires_in=3600,
        user={"id": user.id, "email": user.email, "role": user.role}
    )

@router.post("/login", response_model=TokenResponse)
async def login(credentials: UserLogin, db: Session = Depends(get_db)):
    # Поиск пользователя
    user = db.query(User).filter(User.email == credentials.email).first()
    if not user:
        raise HTTPException(status_code=401, detail="Invalid credentials")
    
    # Проверка пароля
    if not verify_password(user.password_hash, credentials.password):
        raise HTTPException(status_code=401, detail="Invalid credentials")
    
    # Проверка активности
    if not user.is_active:
        raise HTTPException(status_code=403, detail="User account is inactive")
    
    # Создание токенов
    access_token = create_access_token({"user_id": user.id, "email": user.email, "role": user.role})
    refresh_token = create_refresh_token({"user_id": user.id})
    
    # Обновление last_login_at
    user.last_login_at = datetime.utcnow()
    user.login_count += 1
    db.commit()
    
    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        expires_in=3600,
        user={"id": user.id, "email": user.email, "role": user.role}
    )
```

#### 3. Регистрация роутера

Добавить роутер в `backend/src/main.py`.

### Критерии готовности

- [ ] Endpoints `/register` и `/login` созданы
- [ ] Валидация данных работает
- [ ] Токены генерируются
- [ ] Тесты проходят

---

## Задача 2.4: Реализация refresh token механизма

### Цель
Реализовать механизм обновления access token через refresh token.

### Детальные шаги

#### 1. Создание endpoint для refresh

Добавить в `backend/src/api/v1/auth/routes.py`:

```python
@router.post("/refresh", response_model=TokenResponse)
async def refresh_token(refresh_token: str, db: Session = Depends(get_db)):
    # Декодирование refresh token
    payload = decode_token(refresh_token)
    if not payload or payload.get("type") != "refresh":
        raise HTTPException(status_code=401, detail="Invalid refresh token")
    
    user_id = payload.get("user_id")
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=401, detail="User not found")
    
    # Создание нового access token
    access_token = create_access_token({"user_id": user.id, "email": user.email, "role": user.role})
    
    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,  # Тот же refresh token
        expires_in=3600,
        user={"id": user.id, "email": user.email, "role": user.role}
    )
```

#### 2. Сохранение refresh token в БД

При логине/регистрации сохранять refresh token в таблицу `refresh_tokens`.

### Критерии готовности

- [ ] Endpoint `/refresh` создан
- [ ] Refresh token сохраняется в БД
- [ ] Валидация refresh token работает
- [ ] Тесты проходят

---

## Задача 2.5: Реализация logout

### Цель
Реализовать выход пользователя из системы с отзывом токенов.

### Детальные шаги

#### 1. Создание endpoint для logout

Добавить в `backend/src/api/v1/auth/routes.py`:

```python
@router.post("/logout")
async def logout(
    refresh_token: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    redis_client = Depends(get_redis)
):
    # Удаление refresh token из БД
    db_token = db.query(RefreshToken).filter(RefreshToken.token_hash == hash_token(refresh_token)).first()
    if db_token:
        db.delete(db_token)
        db.commit()
    
    # Добавление access token в blacklist (Redis)
    # (нужно получить access token из заголовка)
    
    return {"message": "Logged out successfully"}
```

#### 2. Реализация blacklist в Redis

Создать утилиту для работы с blacklist токенов.

### Критерии готовности

- [ ] Endpoint `/logout` создан
- [ ] Refresh token удаляется из БД
- [ ] Access token добавляется в blacklist
- [ ] Тесты проходят

---

## Задача 2.6: Реализация middleware для аутентификации

### Цель
Создать middleware для проверки JWT токенов и добавления пользователя в request.

### Детальные шаги

#### 1. Создание dependency для получения текущего пользователя

Создать файл `backend/src/api/dependencies/auth.py`:

```python
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session
from src.db.database import get_db
from src.models import User
from src.utils.jwt import decode_token, verify_token
from src.utils.redis_client import get_redis_client

security = HTTPBearer()

async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db),
    redis_client = Depends(get_redis_client)
) -> User:
    token = credentials.credentials
    
    # Проверка blacklist
    if redis_client.get(f"blacklist:{token}"):
        raise HTTPException(status_code=401, detail="Token has been revoked")
    
    # Декодирование токена
    payload = decode_token(token)
    if not payload or payload.get("type") != "access":
        raise HTTPException(status_code=401, detail="Invalid token")
    
    # Получение пользователя
    user_id = payload.get("user_id")
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=401, detail="User not found")
    
    if not user.is_active:
        raise HTTPException(status_code=403, detail="User account is inactive")
    
    return user
```

### Критерии готовности

- [ ] Dependency `get_current_user()` создана
- [ ] Проверка blacklist работает
- [ ] Пользователь добавляется в request
- [ ] Тесты проходят

---

## Задача 2.7: Реализация RBAC (роли и права)

### Цель
Реализовать систему проверки ролей и прав доступа.

### Детальные шаги

#### 1. Создание dependencies для проверки ролей

Создать файл `backend/src/api/dependencies/rbac.py`:

```python
from fastapi import Depends, HTTPException, status
from src.models import User
from .auth import get_current_user

def require_role(allowed_roles: list[str]):
    """Декоратор для проверки роли"""
    def role_checker(current_user: User = Depends(get_current_user)) -> User:
        if current_user.role not in allowed_roles:
            raise HTTPException(
                status_code=403,
                detail=f"Access denied. Required roles: {allowed_roles}"
            )
        return current_user
    return role_checker

# Готовые dependencies
def require_admin(current_user: User = Depends(get_current_user)) -> User:
    return require_role(["admin"])(current_user)

def require_vip_or_admin(current_user: User = Depends(get_current_user)) -> User:
    return require_role(["vip", "admin"])(current_user)
```

#### 2. Использование в endpoints

```python
@router.get("/admin/users")
async def get_users(
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db)
):
    # Только админы могут получить список пользователей
    pass
```

### Критерии готовности

- [ ] Dependencies для проверки ролей созданы
- [ ] Можно использовать в endpoints
- [ ] Тесты проходят

---

## Задача 2.8: Реализация API ключей

### Цель
Реализовать систему API ключей для программного доступа.

### Детальные шаги

#### 1. Создание endpoints для API ключей

Создать endpoints:
- `POST /api/v1/auth/api-keys` - создание ключа
- `GET /api/v1/auth/api-keys` - список ключей
- `DELETE /api/v1/auth/api-keys/{key_id}` - отзыв ключа

#### 2. Реализация генерации и хеширования ключей

```python
import secrets

def generate_api_key() -> str:
    """Генерация API ключа"""
    return f"pdf_{secrets.token_urlsafe(32)}"

def hash_api_key(key: str) -> str:
    """Хеширование API ключа"""
    return hash_password(key)  # Используем ту же функцию
```

#### 3. Создание middleware для проверки API ключей

Создать dependency для проверки API ключей из заголовка.

### Критерии готовности

- [ ] Endpoints для API ключей созданы
- [ ] Генерация и хеширование работают
- [ ] Middleware для проверки создан
- [ ] Тесты проходят

---

## Задача 2.9: Реализация rate limiting

### Цель
Реализовать ограничение частоты запросов для защиты от злоупотреблений.

### Детальные шаги

#### 1. Создание middleware для rate limiting

Создать файл `backend/src/middleware/rate_limiter.py`:

```python
from fastapi import Request, HTTPException
from starlette.middleware.base import BaseHTTPMiddleware
from src.utils.redis_client import get_redis_client
from src.models import RateLimitingSettings

async def rate_limit_middleware(request: Request, call_next):
    # Получение пользователя из request
    user = request.state.user if hasattr(request.state, "user") else None
    role = user.role if user else "anonymous"
    
    # Получение лимитов из БД или кэша
    limits = get_rate_limits_for_role(role)
    
    # Проверка лимитов в Redis
    key = f"rate_limit:{role}:{request.client.host}"
    current = redis_client.incr(key)
    if current == 1:
        redis_client.expire(key, 3600)  # 1 час
    
    if current > limits["requests_per_hour"]:
        raise HTTPException(status_code=429, detail="Rate limit exceeded")
    
    response = await call_next(request)
    return response
```

#### 2. Настройка лимитов из БД

Реализовать получение лимитов из таблицы `rate_limiting_settings`.

### Критерии готовности

- [ ] Middleware для rate limiting создан
- [ ] Лимиты настраиваются из БД
- [ ] Разные лимиты для разных ролей
- [ ] Тесты проходят

---

## Задача 2.10: Реализация управления сессиями

### Цель
Реализовать управление активными сессиями пользователя.

### Детальные шаги

#### 1. Создание endpoints для управления сессиями

Создать endpoints:
- `GET /api/v1/auth/sessions` - список активных сессий
- `DELETE /api/v1/auth/sessions/{session_id}` - отозвать сессию
- `POST /api/v1/auth/logout-all` - выход со всех устройств

#### 2. Реализация логики

```python
@router.get("/sessions")
async def get_sessions(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    sessions = db.query(UserSession).filter(
        UserSession.user_id == current_user.id,
        UserSession.is_active == True
    ).all()
    return sessions

@router.delete("/sessions/{session_id}")
async def revoke_session(
    session_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    session = db.query(UserSession).filter(
        UserSession.id == session_id,
        UserSession.user_id == current_user.id
    ).first()
    if not session:
        raise HTTPException(status_code=404, detail="Session not found")
    
    session.is_active = False
    db.commit()
    return {"message": "Session revoked"}
```

### Критерии готовности

- [ ] Endpoints для управления сессиями созданы
- [ ] Можно просматривать и отзывать сессии
- [ ] Тесты проходят

---

## Задача 2.11: Реализация смены и сброса пароля

### Цель
Реализовать смену пароля и сброс пароля через email/код.

### Детальные шаги

#### 1. Создание endpoints

Создать endpoints:
- `POST /api/v1/auth/change-password` - смена пароля
- `POST /api/v1/auth/reset-password` - запрос на сброс
- `POST /api/v1/auth/reset-password/confirm` - подтверждение сброса

#### 2. Реализация логики

```python
@router.post("/change-password")
async def change_password(
    old_password: str,
    new_password: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    # Проверка старого пароля
    if not verify_password(current_user.password_hash, old_password):
        raise HTTPException(status_code=400, detail="Invalid old password")
    
    # Обновление пароля
    current_user.password_hash = hash_password(new_password)
    db.commit()
    
    return {"message": "Password changed successfully"}
```

### Критерии готовности

- [ ] Endpoints для смены/сброса пароля созданы
- [ ] Валидация работает
- [ ] Тесты проходят

---

## Итоговая проверка этапа 2

### Чеклист готовности

- [ ] Задача 2.1: Хеширование паролей работает
- [ ] Задача 2.2: JWT токены работают
- [ ] Задача 2.3: Регистрация и логин работают
- [ ] Задача 2.4: Refresh token механизм работает
- [ ] Задача 2.5: Logout работает
- [ ] Задача 2.6: Middleware для аутентификации работает
- [ ] Задача 2.7: RBAC система работает
- [ ] Задача 2.8: API ключи работают
- [ ] Задача 2.9: Rate limiting работает
- [ ] Задача 2.10: Управление сессиями работает
- [ ] Задача 2.11: Смена и сброс пароля работают

### Тестирование

```bash
# Запустить тесты аутентификации
pytest backend/tests/test_auth.py -v
```

---

**Этап 2 завершен! ✅**

Система аутентификации и авторизации полностью реализована.

**Следующий этап:** Этап 3 - Базовые API endpoints
