# API_KEYS_ARCHITECTURE.md - Архитектура API ключей

**Дата:** 2025-12-14  
**Статус:** Детальное проектирование

---

## 🎯 Цель документа

Определить полную архитектуру API ключей для системы PDF Check Auth: формат ключей, алгоритм генерации, хранение, валидация, управление правами доступа, безопасность.

---

## 🔑 Формат API ключей

### Структура ключа:

**Формат:** `{prefix}_{environment}_{random_part}`

**Примеры:**
- `pk_live_abc123def456ghi789jkl012mno345pqr678stu901vwx234yz`
- `pk_test_xyz789abc123def456ghi789jkl012mno345pqr678stu901`

### Компоненты:

1. **Префикс:** `pk_` (public key) - идентификатор типа ключа
2. **Окружение:** `live_` или `test_` - окружение использования
3. **Случайная часть:** 48 символов (base62: a-z, A-Z, 0-9)

**Общая длина:** 56 символов

---

## 🔐 Алгоритм генерации ключей

### Процесс генерации:

```python
# Псевдокод
import secrets
import hashlib
import base64

def generate_api_key(environment: str = "live") -> tuple[str, str]:
    """
    Генерирует новый API ключ
    
    Returns:
        (full_key, key_prefix): Полный ключ и префикс для отображения
    """
    # Генерируем случайную часть (48 символов, base62)
    random_part = secrets.token_urlsafe(36)[:48]  # Безопасная генерация
    
    # Формируем полный ключ
    prefix = "pk_"
    env_part = f"{environment}_"
    full_key = f"{prefix}{env_part}{random_part}"
    
    # Вычисляем хеш для хранения
    key_hash = hashlib.sha256(full_key.encode()).hexdigest()
    
    # Префикс для отображения (первые 12 символов)
    key_prefix = full_key[:12] + "***"
    
    return full_key, key_hash, key_prefix
```

### Пример генерации:

```python
full_key, key_hash, key_prefix = generate_api_key("live")
# full_key: "pk_live_abc123def456ghi789jkl012mno345pqr678stu901vwx234yz"
# key_hash: "a1b2c3d4e5f6..."
# key_prefix: "pk_live_abc***"
```

---

## 🗄️ Хранение API ключей

### Принцип безопасности:

**Никогда не храним полный ключ в БД!**

**Храним:**
- `key_hash` - SHA-256 хеш полного ключа
- `key_prefix` - первые символы для отображения

**Не храним:**
- Полный ключ (показывается только один раз при создании)

### Таблица `api_keys`:

**Схема (уже определена в DATABASE_SCHEMA.md):**

```sql
CREATE TABLE api_keys (
    id SERIAL PRIMARY KEY,
    key_id VARCHAR(50) UNIQUE NOT NULL,  -- key_123
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    key_hash VARCHAR(64) NOT NULL UNIQUE,  -- SHA-256 хеш
    key_prefix VARCHAR(20) NOT NULL,  -- pk_live_abc***
    name VARCHAR(255) NOT NULL,
    description TEXT,
    permissions JSONB DEFAULT '{}'::jsonb,
    is_active BOOLEAN DEFAULT true,
    expires_at TIMESTAMP,
    last_used_at TIMESTAMP,
    usage_count INTEGER DEFAULT 0,
    last_used_ip VARCHAR(45),
    created_at TIMESTAMP NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMP NOT NULL DEFAULT NOW(),
    revoked_at TIMESTAMP,
    revoked_by INTEGER REFERENCES users(id)
);
```

---

## ✅ Валидация API ключей

### Процесс валидации:

**Алгоритм:**

```python
# Псевдокод
def validate_api_key(api_key: str) -> dict:
    """
    Валидирует API ключ
    
    Returns:
        {
            "valid": bool,
            "api_key_record": ApiKey | None,
            "error": str | None
        }
    """
    # 1. Проверяем формат ключа
    if not api_key.startswith("pk_"):
        return {
            "valid": False,
            "api_key_record": None,
            "error": "Invalid API key format"
        }
    
    # 2. Вычисляем хеш ключа
    key_hash = hashlib.sha256(api_key.encode()).hexdigest()
    
    # 3. Ищем ключ в БД
    api_key_record = db.query(api_keys).filter(
        api_keys.key_hash == key_hash
    ).first()
    
    if not api_key_record:
        return {
            "valid": False,
            "api_key_record": None,
            "error": "API key not found"
        }
    
    # 4. Проверяем активность
    if not api_key_record.is_active:
        return {
            "valid": False,
            "api_key_record": api_key_record,
            "error": "API key is inactive"
        }
    
    # 5. Проверяем срок действия
    if api_key_record.expires_at and api_key_record.expires_at < datetime.utcnow():
        return {
            "valid": False,
            "api_key_record": api_key_record,
            "error": "API key expired"
        }
    
    # 6. Проверяем статус пользователя
    user = db.query(users).filter(users.id == api_key_record.user_id).first()
    if not user or not user.is_active or user.is_blocked:
        return {
            "valid": False,
            "api_key_record": api_key_record,
            "error": "User account is inactive or blocked"
        }
    
    # 7. Обновляем статистику использования
    api_key_record.last_used_at = datetime.utcnow()
    api_key_record.usage_count += 1
    api_key_record.last_used_ip = get_client_ip()
    db.commit()
    
    return {
        "valid": True,
        "api_key_record": api_key_record,
        "error": None
    }
```

---

## 🔒 Использование API ключей в запросах

### Заголовок Authorization:

**Формат:**
```
Authorization: Bearer {api_key}
```

**Пример:**
```
Authorization: Bearer pk_live_abc123def456ghi789jkl012mno345pqr678stu901vwx234yz
```

### Middleware для валидации:

```python
# Псевдокод
from fastapi import Request, HTTPException
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials

security = HTTPBearer()

async def verify_api_key(
    request: Request,
    credentials: HTTPAuthorizationCredentials = Depends(security)
) -> api_keys:
    """
    Middleware для валидации API ключа
    """
    api_key = credentials.credentials
    
    # Валидируем ключ
    validation_result = validate_api_key(api_key)
    
    if not validation_result["valid"]:
        raise HTTPException(
            status_code=401,
            detail={
                "error": {
                    "code": "API_KEY_INVALID",
                    "message": validation_result["error"]
                }
            }
        )
    
    # Сохраняем в request state
    request.state.api_key = validation_result["api_key_record"]
    request.state.user_id = validation_result["api_key_record"].user_id
    
    return validation_result["api_key_record"]
```

### Использование в endpoints:

```python
# Псевдокод
@app.get("/api/v1/documents")
async def get_documents(
    api_key: api_keys = Depends(verify_api_key)
):
    """
    Получение списка документов через API ключ
    """
    user_id = api_key.user_id
    
    # Проверяем права доступа
    if not api_key.permissions.get("documents", {}).get("read", False):
        raise HTTPException(
            status_code=403,
            detail={
                "error": {
                    "code": "INSUFFICIENT_PERMISSIONS",
                    "message": "API key does not have read permission for documents"
                }
            }
        )
    
    # Получаем документы пользователя
    documents = db.query(documents).filter(
        documents.user_id == user_id
    ).all()
    
    return {"documents": documents}
```

---

## 🎛️ Управление правами доступа

### Структура permissions JSONB:

```json
{
    "documents": {
        "read": true,
        "write": true,
        "delete": false
    },
    "batch": {
        "read": true,
        "write": false
    },
    "settings": {
        "read": false,
        "write": false
    },
    "statistics": {
        "read": true,
        "write": false
    },
    "exports": {
        "read": true,
        "write": true
    }
}
```

### Проверка прав:

```python
# Псевдокод
def check_permission(api_key: api_keys, resource: str, action: str) -> bool:
    """
    Проверяет права доступа API ключа
    
    Args:
        api_key: Запись API ключа
        resource: Ресурс (documents, batch, settings, etc.)
        action: Действие (read, write, delete)
    
    Returns:
        bool: Есть ли право доступа
    """
    permissions = api_key.permissions
    
    # Проверяем права на ресурс
    resource_perms = permissions.get(resource, {})
    
    # Если права не определены, по умолчанию запрещено
    if not resource_perms:
        return False
    
    # Проверяем конкретное действие
    return resource_perms.get(action, False)
```

---

## 📝 Создание API ключа

### Процесс создания:

**1. Пользователь создает ключ через веб-интерфейс:**

```python
# Псевдокод
@app.post("/api/v1/auth/api-keys")
async def create_api_key(
    request: CreateAPIKeyRequest,
    current_user: users = Depends(get_current_user)
):
    """
    Создает новый API ключ
    """
    # Генерируем ключ
    full_key, key_hash, key_prefix = generate_api_key(
        environment=request.environment  # "live" или "test"
    )
    
    # Создаем key_id
    key_id = f"key_{secrets.token_hex(8)}"
    
    # Сохраняем в БД
    api_key = api_keys(
        key_id=key_id,
        user_id=current_user.id,
        key_hash=key_hash,
        key_prefix=key_prefix,
        name=request.name,
        description=request.description,
        permissions=request.permissions or get_default_permissions(current_user.role),
        expires_at=request.expires_at,
        is_active=True
    )
    
    db.add(api_key)
    db.commit()
    
    # Возвращаем полный ключ (только один раз!)
    return {
        "api_key": full_key,  # Показывается только один раз!
        "key_id": key_id,
        "key_prefix": key_prefix,
        "name": api_key.name,
        "created_at": api_key.created_at.isoformat(),
        "warning": "Сохраните этот ключ! Он больше не будет показан."
    }
```

**2. Получение списка ключей (без полных ключей):**

```python
# Псевдокод
@app.get("/api/v1/auth/api-keys")
async def list_api_keys(
    current_user: users = Depends(get_current_user)
):
    """
    Получает список API ключей пользователя
    """
    keys = db.query(api_keys).filter(
        api_keys.user_id == current_user.id
    ).all()
    
    return {
        "api_keys": [
            {
                "key_id": key.key_id,
                "key_prefix": key.key_prefix,
                "name": key.name,
                "description": key.description,
                "is_active": key.is_active,
                "last_used_at": key.last_used_at.isoformat() if key.last_used_at else None,
                "usage_count": key.usage_count,
                "created_at": key.created_at.isoformat(),
                "expires_at": key.expires_at.isoformat() if key.expires_at else None
            }
            for key in keys
        ]
    }
```

---

## 🔄 Отзыв API ключа

### Процесс отзыва:

```python
# Псевдокод
@app.delete("/api/v1/auth/api-keys/{key_id}")
async def revoke_api_key(
    key_id: str,
    current_user: users = Depends(get_current_user)
):
    """
    Отзывает API ключ
    """
    api_key = db.query(api_keys).filter(
        api_keys.key_id == key_id,
        api_keys.user_id == current_user.id
    ).first()
    
    if not api_key:
        raise HTTPException(status_code=404, detail="API key not found")
    
    # Отзываем ключ
    api_key.is_active = False
    api_key.revoked_at = datetime.utcnow()
    api_key.revoked_by = current_user.id
    
    db.commit()
    
    return {
        "message": "API key revoked successfully",
        "key_id": key_id,
        "revoked_at": api_key.revoked_at.isoformat()
    }
```

---

## 🔐 Безопасность API ключей

### Правила безопасности:

1. **Хранение:**
   - ✅ Храним только хеш ключа (SHA-256)
   - ✅ Никогда не храним полный ключ
   - ✅ Показываем полный ключ только один раз при создании

2. **Передача:**
   - ✅ Используем HTTPS для всех запросов
   - ✅ Передаем ключ в заголовке Authorization
   - ✅ Не передаем ключ в URL параметрах

3. **Валидация:**
   - ✅ Проверяем формат ключа
   - ✅ Проверяем хеш в БД
   - ✅ Проверяем активность и срок действия
   - ✅ Проверяем статус пользователя

4. **Мониторинг:**
   - ✅ Логируем все использования ключей
   - ✅ Отслеживаем подозрительную активность
   - ✅ Автоматическая блокировка при подозрении

5. **Ротация:**
   - ✅ Рекомендуется регулярная ротация ключей
   - ✅ Возможность установить срок действия
   - ✅ Автоматическое истечение срока действия

---

## 📊 Статистика использования

### Отслеживаемые метрики:

1. **usage_count** - количество использований
2. **last_used_at** - последнее использование
3. **last_used_ip** - IP адрес последнего использования
4. **created_at** - дата создания
5. **expires_at** - срок действия

### API для статистики:

```
GET /api/v1/auth/api-keys/{key_id}/stats
```

**Response:**
```json
{
    "key_id": "key_123",
    "usage_count": 1523,
    "last_used_at": "2025-01-15T10:30:25Z",
    "last_used_ip": "192.168.1.100",
    "created_at": "2025-01-01T00:00:00Z",
    "usage_by_day": [
        {"date": "2025-01-15", "count": 45},
        {"date": "2025-01-14", "count": 38}
    ]
}
```

---

## 🚨 Обнаружение подозрительной активности

### Признаки подозрительной активности:

1. **Необычный IP адрес** - использование с нового IP
2. **Высокая частота запросов** - превышение нормального использования
3. **Необычные паттерны** - запросы к необычным endpoints
4. **Использование отозванного ключа** - попытка использовать отозванный ключ

### Автоматическая блокировка:

```python
# Псевдокод
def check_suspicious_activity(api_key: api_keys, request_ip: str):
    """
    Проверяет подозрительную активность
    """
    # Проверяем новый IP
    if api_key.last_used_ip and api_key.last_used_ip != request_ip:
        # Логируем смену IP
        log.warning(f"API key {api_key.key_id} used from new IP: {request_ip}")
    
    # Проверяем частоту запросов
    if api_key.usage_count > 0:
        time_since_last_use = datetime.utcnow() - api_key.last_used_at
        if time_since_last_use.total_seconds() < 1:
            # Слишком частые запросы
            log.warning(f"API key {api_key.key_id} used too frequently")
            
            # Временно блокируем (на 5 минут)
            api_key.is_active = False
            db.commit()
            
            # Планируем разблокировку
            schedule_unblock(api_key.key_id, delay_minutes=5)
```

---

## ✅ Резюме

### Архитектура API ключей:

1. ✅ **Формат ключа** - `pk_{environment}_{48_chars}` (56 символов)
2. ✅ **Генерация** - безопасная генерация с использованием secrets
3. ✅ **Хранение** - только хеш (SHA-256), полный ключ показывается один раз
4. ✅ **Валидация** - проверка формата, хеша, активности, срока действия
5. ✅ **Права доступа** - JSONB структура permissions
6. ✅ **Безопасность** - HTTPS, логирование, мониторинг подозрительной активности
7. ✅ **Управление** - создание, список, отзыв через API

### Ключевые особенности:

- ✅ Безопасное хранение (только хеш)
- ✅ Гибкие права доступа
- ✅ Отслеживание использования
- ✅ Автоматическая блокировка при подозрении
- ✅ Срок действия ключей

---

**Архитектура API ключей готова к реализации!**
