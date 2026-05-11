# SESSIONS_ARCHITECTURE.md - Архитектура хранения сессий

**Дата:** 2025-12-14  
**Статус:** Детальное проектирование

---

## 🎯 Цель документа

Определить полную архитектуру хранения сессий для системы PDF Check Auth: JWT токены, refresh tokens в БД, blacklist токенов в Redis, управление сессиями, безопасность.

---

## 🔐 Архитектура аутентификации

### Принцип: JWT Access Token + Refresh Token

**Access Token:**
- Короткоживущий (1 час)
- Stateless (не хранится в БД)
- Содержит минимальную информацию
- Используется для доступа к API

**Refresh Token:**
- Долгоживущий (24 часа)
- Хранится в БД (таблица `refresh_tokens`)
- Может быть отозван
- Используется для получения нового access token

**Blacklist:**
- Хранится в Redis
- Для отозванных access токенов до истечения срока
- TTL равен времени жизни access token

---

## 📋 JWT Access Token

### Структура токена:

**Header:**
```json
{
    "alg": "HS256",
    "typ": "JWT"
}
```

**Payload:**
```json
{
    "user_id": 123,
    "email": "user@example.com",
    "company_id": 456,
    "role": "vip",
    "iat": 1702569600,
    "exp": 1702573200,  // 1 час
    "type": "access",
    "jti": "jwt_id_abc123"  // JWT ID для blacklist
}
```

### Генерация:

```python
# Псевдокод
import jwt
from datetime import datetime, timedelta

def generate_access_token(user: users) -> str:
    """
    Генерирует JWT access token
    """
    payload = {
        "user_id": user.id,
        "email": user.email,
        "company_id": user.company_id,
        "role": user.role,
        "iat": datetime.utcnow(),
        "exp": datetime.utcnow() + timedelta(hours=1),
        "type": "access",
        "jti": generate_jwt_id()  # Уникальный ID для blacklist
    }
    
    secret = get_jwt_secret()
    token = jwt.encode(payload, secret, algorithm="HS256")
    
    return token
```

### Валидация:

```python
# Псевдокод
def validate_access_token(token: str) -> dict:
    """
    Валидирует JWT access token
    """
    try:
        # Декодируем токен
        payload = jwt.decode(token, get_jwt_secret(), algorithms=["HS256"])
        
        # Проверяем тип токена
        if payload.get("type") != "access":
            raise ValueError("Invalid token type")
        
        # Проверяем blacklist в Redis
        jti = payload.get("jti")
        if jti and is_token_blacklisted(jti):
            raise ValueError("Token is blacklisted")
        
        return payload
    
    except jwt.ExpiredSignatureError:
        raise ValueError("Token expired")
    except jwt.InvalidTokenError:
        raise ValueError("Invalid token")
```

---

## 🔄 Refresh Token

### Структура токена:

**Payload:**
```json
{
    "user_id": 123,
    "token_id": "uuid-v4",  // Уникальный ID токена для отзыва
    "iat": 1702569600,
    "exp": 1702584000,  // 24 часа
    "type": "refresh"
}
```

### Генерация и хранение:

```python
# Псевдокод
import uuid
import hashlib
from datetime import datetime, timedelta

def generate_refresh_token(user: users, device_info: dict, ip_address: str) -> tuple[str, refresh_tokens]:
    """
    Генерирует refresh token и сохраняет в БД
    
    Returns:
        (token_string, refresh_token_record)
    """
    # Генерируем уникальный ID токена
    token_id = str(uuid.uuid4())
    
    # Генерируем случайную часть токена
    random_part = secrets.token_urlsafe(32)
    
    # Формируем полный токен
    token_string = f"{token_id}:{random_part}"
    
    # Вычисляем хеш для хранения
    token_hash = hashlib.sha256(token_string.encode()).hexdigest()
    
    # Создаем payload для JWT
    payload = {
        "user_id": user.id,
        "token_id": token_id,
        "iat": datetime.utcnow(),
        "exp": datetime.utcnow() + timedelta(hours=24),
        "type": "refresh"
    }
    
    # Подписываем токен
    secret = get_jwt_secret()
    jwt_token = jwt.encode(payload, secret, algorithm="HS256")
    
    # Сохраняем в БД
    refresh_token = refresh_tokens(
        user_id=user.id,
        token_id=token_id,
        token_hash=token_hash,
        device_info=device_info,
        ip_address=ip_address,
        expires_at=datetime.utcnow() + timedelta(hours=24),
        is_revoked=False
    )
    
    db.add(refresh_token)
    db.commit()
    
    return jwt_token, refresh_token
```

### Валидация refresh token:

```python
# Псевдокод
def validate_refresh_token(token: str) -> dict:
    """
    Валидирует refresh token
    """
    try:
        # Декодируем JWT
        payload = jwt.decode(token, get_jwt_secret(), algorithms=["HS256"])
        
        # Проверяем тип токена
        if payload.get("type") != "refresh":
            raise ValueError("Invalid token type")
        
        token_id = payload.get("token_id")
        if not token_id:
            raise ValueError("Token ID missing")
        
        # Проверяем в БД
        refresh_token = db.query(refresh_tokens).filter(
            refresh_tokens.token_id == token_id,
            refresh_tokens.is_revoked == False,
            refresh_tokens.expires_at > datetime.utcnow()
        ).first()
        
        if not refresh_token:
            raise ValueError("Refresh token not found or expired")
        
        # Обновляем last_used_at
        refresh_token.last_used_at = datetime.utcnow()
        db.commit()
        
        return {
            "user_id": refresh_token.user_id,
            "token_id": token_id,
            "refresh_token": refresh_token
        }
    
    except jwt.ExpiredSignatureError:
        raise ValueError("Refresh token expired")
    except jwt.InvalidTokenError:
        raise ValueError("Invalid refresh token")
```

---

## 🚫 Blacklist токенов

### Стратегия хранения:

**Хранение в Redis:**
- Ключ: `blacklist:jwt:{jti}`
- Значение: `1` (или timestamp отзыва)
- TTL: Равен времени жизни access token (1 час)

### Добавление в blacklist:

```python
# Псевдокод
def blacklist_token(jti: str, expires_in: int = 3600):
    """
    Добавляет токен в blacklist
    """
    redis_client.setex(
        f"blacklist:jwt:{jti}",
        expires_in,
        "1"
    )
```

### Проверка blacklist:

```python
# Псевдокод
def is_token_blacklisted(jti: str) -> bool:
    """
    Проверяет, находится ли токен в blacklist
    """
    if not jti:
        return False
    
    result = redis_client.get(f"blacklist:jwt:{jti}")
    return result is not None
```

---

## 🔄 Процесс аутентификации

### 1. Логин:

```python
# Псевдокод
@app.post("/api/v1/auth/login")
async def login(request: LoginRequest):
    """
    Аутентификация пользователя
    """
    # Проверяем учетные данные
    user = authenticate_user(request.email, request.password)
    
    if not user:
        raise AuthenticationError("INVALID_CREDENTIALS", "Неверные учетные данные")
    
    # Генерируем токены
    access_token = generate_access_token(user)
    refresh_token, refresh_token_record = generate_refresh_token(
        user,
        device_info=request.device_info,
        ip_address=get_client_ip(request)
    )
    
    # Обновляем last_login_at
    user.last_login_at = datetime.utcnow()
    user.login_count += 1
    db.commit()
    
    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_type": "Bearer",
        "expires_in": 3600,
        "user": {
            "id": user.id,
            "email": user.email,
            "role": user.role,
            "company_id": user.company_id
        }
    }
```

### 2. Обновление токена:

```python
# Псевдокод
@app.post("/api/v1/auth/refresh")
async def refresh_token(request: RefreshTokenRequest):
    """
    Обновляет access token используя refresh token
    """
    # Валидируем refresh token
    validation_result = validate_refresh_token(request.refresh_token)
    
    user_id = validation_result["user_id"]
    user = db.query(users).filter(users.id == user_id).first()
    
    # Генерируем новый access token
    new_access_token = generate_access_token(user)
    
    return {
        "access_token": new_access_token,
        "token_type": "Bearer",
        "expires_in": 3600
    }
```

### 3. Выход (Logout):

```python
# Псевдокод
@app.post("/api/v1/auth/logout")
async def logout(
    request: Request,
    current_user: users = Depends(get_current_user)
):
    """
    Выход пользователя
    """
    # Получаем refresh token из запроса
    refresh_token = request.json().get("refresh_token")
    
    if refresh_token:
        # Отзываем refresh token
        validation_result = validate_refresh_token(refresh_token)
        token_id = validation_result["token_id"]
        
        refresh_token_record = db.query(refresh_tokens).filter(
            refresh_tokens.token_id == token_id
        ).first()
        
        if refresh_token_record:
            refresh_token_record.is_revoked = True
            refresh_token_record.revoked_at = datetime.utcnow()
            refresh_token_record.revoked_reason = "User logout"
            db.commit()
    
    # Добавляем access token в blacklist
    access_token = get_access_token_from_request(request)
    if access_token:
        try:
            payload = jwt.decode(access_token, get_jwt_secret(), algorithms=["HS256"], options={"verify_exp": False})
            jti = payload.get("jti")
            if jti:
                # Вычисляем оставшееся время жизни токена
                exp = payload.get("exp")
                if exp:
                    expires_in = max(0, exp - int(datetime.utcnow().timestamp()))
                    blacklist_token(jti, expires_in)
        except:
            pass  # Игнорируем ошибки декодирования
    
    return {"message": "Logged out successfully"}
```

### 4. Выход со всех устройств:

```python
# Псевдокод
@app.post("/api/v1/auth/logout-all")
async def logout_all(
    current_user: users = Depends(get_current_user)
):
    """
    Отзывает все refresh tokens пользователя
    """
    # Отзываем все активные refresh tokens
    db.query(refresh_tokens).filter(
        refresh_tokens.user_id == current_user.id,
        refresh_tokens.is_revoked == False
    ).update({
        "is_revoked": True,
        "revoked_at": datetime.utcnow(),
        "revoked_reason": "Logout all devices"
    })
    
    db.commit()
    
    return {
        "message": "All sessions revoked successfully",
        "revoked_count": db.query(refresh_tokens).filter(
            refresh_tokens.user_id == current_user.id,
            refresh_tokens.is_revoked == True
        ).count()
    }
```

---

## 📊 Управление сессиями

### Получение списка активных сессий:

```python
# Псевдокод
@app.get("/api/v1/auth/sessions")
async def get_sessions(
    current_user: users = Depends(get_current_user)
):
    """
    Получает список активных сессий пользователя
    """
    sessions = db.query(refresh_tokens).filter(
        refresh_tokens.user_id == current_user.id,
        refresh_tokens.is_revoked == False,
        refresh_tokens.expires_at > datetime.utcnow()
    ).all()
    
    return {
        "sessions": [
            {
                "token_id": session.token_id,
                "device_info": session.device_info,
                "ip_address": session.ip_address,
                "created_at": session.created_at.isoformat(),
                "last_used_at": session.last_used_at.isoformat() if session.last_used_at else None,
                "expires_at": session.expires_at.isoformat()
            }
            for session in sessions
        ]
    }
```

### Отзыв конкретной сессии:

```python
# Псевдокод
@app.delete("/api/v1/auth/sessions/{token_id}")
async def revoke_session(
    token_id: str,
    current_user: users = Depends(get_current_user)
):
    """
    Отзывает конкретную сессию
    """
    session = db.query(refresh_tokens).filter(
        refresh_tokens.token_id == token_id,
        refresh_tokens.user_id == current_user.id
    ).first()
    
    if not session:
        raise NotFoundError("session", token_id)
    
    session.is_revoked = True
    session.revoked_at = datetime.utcnow()
    session.revoked_reason = "Manual revocation"
    
    db.commit()
    
    return {"message": "Session revoked successfully"}
```

---

## 🧹 Очистка истекших токенов

### Автоматическая очистка:

**1. Очистка истекших refresh tokens:**

```python
# Псевдокод
def cleanup_expired_refresh_tokens():
    """
    Удаляет истекшие refresh tokens (запускается по cron)
    """
    # Удаляем истекшие токены старше 7 дней
    cutoff_date = datetime.utcnow() - timedelta(days=7)
    
    deleted = db.query(refresh_tokens).filter(
        refresh_tokens.expires_at < cutoff_date
    ).delete()
    
    db.commit()
    
    return {"deleted_count": deleted}
```

**2. Очистка blacklist в Redis:**

```python
# Псевдокод
def cleanup_blacklist():
    """
    Очищает истекшие записи из blacklist (Redis автоматически удаляет по TTL)
    """
    # Redis автоматически удаляет ключи с истекшим TTL
    # Можно периодически проверять и удалять вручную
    pass
```

---

## 🔒 Безопасность сессий

### Правила безопасности:

1. **Хранение токенов:**
   - ✅ Access token - не хранится в БД (stateless)
   - ✅ Refresh token - хранится как хеш в БД
   - ✅ Blacklist - хранится в Redis с TTL

2. **Валидация:**
   - ✅ Проверка подписи JWT
   - ✅ Проверка срока действия
   - ✅ Проверка blacklist для access token
   - ✅ Проверка активности refresh token в БД

3. **Отзыв токенов:**
   - ✅ Refresh token - помечается как отозванный в БД
   - ✅ Access token - добавляется в blacklist Redis
   - ✅ Автоматический отзыв при смене пароля

4. **Мониторинг:**
   - ✅ Логирование всех использований refresh tokens
   - ✅ Отслеживание подозрительной активности
   - ✅ Автоматическая блокировка при подозрении

---

## 🔄 Автоматический отзыв при смене пароля

```python
# Псевдокод
def change_password(user_id: int, new_password: str):
    """
    Смена пароля пользователя
    """
    # Обновляем пароль
    user = db.query(users).filter(users.id == user_id).first()
    user.password_hash = hash_password(new_password)
    db.commit()
    
    # Отзываем все refresh tokens (кроме текущего, если нужно)
    db.query(refresh_tokens).filter(
        refresh_tokens.user_id == user_id,
        refresh_tokens.is_revoked == False
    ).update({
        "is_revoked": True,
        "revoked_at": datetime.utcnow(),
        "revoked_reason": "Password changed"
    })
    
    db.commit()
    
    return {"message": "Password changed. All sessions revoked."}
```

---

## 📊 Статистика сессий

### Метрики:

1. **Активные сессии** - количество активных refresh tokens
2. **Использование токенов** - частота использования refresh tokens
3. **Отозванные токены** - количество отозванных токенов
4. **Blacklist размер** - количество токенов в blacklist

### API для статистики:

```
GET /api/v1/auth/sessions/stats
```

**Response:**
```json
{
    "active_sessions": 5,
    "total_sessions": 12,
    "revoked_sessions": 7,
    "blacklist_size": 23,
    "sessions_by_device": {
        "Chrome": 3,
        "Firefox": 1,
        "Mobile": 1
    }
}
```

---

## ✅ Резюме

### Архитектура хранения сессий:

1. ✅ **Access Token** - JWT, stateless, 1 час, blacklist в Redis
2. ✅ **Refresh Token** - JWT, хранится в БД как хеш, 24 часа
3. ✅ **Blacklist** - Redis с TTL равным времени жизни access token
4. ✅ **Управление** - создание, обновление, отзыв, список сессий
5. ✅ **Безопасность** - валидация, мониторинг, автоматический отзыв
6. ✅ **Очистка** - автоматическое удаление истекших токенов

### Ключевые решения:

- ✅ Refresh tokens в БД для возможности отзыва
- ✅ Blacklist в Redis для быстрой проверки access tokens
- ✅ Автоматический отзыв при смене пароля
- ✅ Управление сессиями через веб-интерфейс

---

**Архитектура хранения сессий готова к реализации!**
