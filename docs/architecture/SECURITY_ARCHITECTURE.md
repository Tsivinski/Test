# SECURITY_ARCHITECTURE.md - Архитектура безопасности

**Дата:** 2025-12-14  
**Статус:** Концептуальное проектирование

---

## 🎯 Цель документа

Определить стратегию безопасности системы PDF Check Auth: аутентификация, авторизация, защита данных, безопасность API и файлов.

---

## 🔐 Общие принципы безопасности

### 1. Defense in Depth (Многоуровневая защита)
- Защита на всех уровнях: сеть, приложение, данные
- Не полагаться на один механизм защиты

### 2. Principle of Least Privilege (Принцип наименьших привилегий)
- Пользователи получают минимально необходимые права
- Разделение ролей: user, vip, admin

### 3. Secure by Default
- Безопасные настройки по умолчанию
- Явное включение небезопасных функций

### 4. Fail Secure
- При ошибках система должна оставаться в безопасном состоянии
- Не раскрывать внутреннюю информацию об ошибках

---

## 👤 Аутентификация (Authentication)

### Методы аутентификации:

#### 1. **Веб-интерфейс - JWT токены**

**Процесс:**
1. Пользователь вводит email/username и пароль
2. Сервер проверяет учетные данные
3. Сервер выдает JWT Access Token и Refresh Token
4. Клиент сохраняет токены и использует Access Token в заголовках запросов

**Структура JWT Access Token:**
```json
{
    "header": {
        "alg": "HS256",
        "typ": "JWT"
    },
    "payload": {
        "user_id": 123,
        "email": "user@example.com",
        "company_id": 456,
        "role": "vip",
        "iat": 1702569600,
        "exp": 1702573200,  // 1 час
        "type": "access"
    }
}
```

**Структура JWT Refresh Token:**
```json
{
    "payload": {
        "user_id": 123,
        "token_id": "uuid-v4",  // Уникальный ID токена для отзыва
        "iat": 1702569600,
        "exp": 1702584000,  // 24 часа
        "type": "refresh"
    }
}
```

**API endpoints:**

**POST `/api/v1/auth/login`**
```json
Request:
{
    "email": "user@example.com",
    "password": "secure_password"
}

Response:
{
    "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
    "refresh_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
    "token_type": "Bearer",
    "expires_in": 3600,
    "user": {
        "id": 123,
        "email": "user@example.com",
        "role": "vip",
        "company_id": 456
    }
}
```

**POST `/api/v1/auth/refresh`**
```json
Request:
{
    "refresh_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9..."
}

Response:
{
    "access_token": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9...",
    "token_type": "Bearer",
    "expires_in": 3600
}
```

**POST `/api/v1/auth/logout`**
- Отзывает refresh token
- Добавляет access token в blacklist (до истечения срока)

**POST `/api/v1/auth/logout-all`**
- Отзывает все refresh tokens пользователя
- Полезно при компрометации аккаунта

---

#### 2. **API доступ - API ключи**

**Для программного доступа (без веб-интерфейса):**

**Генерация API ключа:**
- Пользователь создает API ключ через веб-интерфейс
- Ключ генерируется как случайная строка (32+ символов)
- Хранится в БД как SHA-256 хеш
- Отображается пользователю только один раз при создании

**Использование:**
```
Authorization: Bearer {api_key}
```

**API endpoints:**

**POST `/api/v1/auth/api-keys`** (создать новый ключ)
```json
Request:
{
    "name": "Production API Key",
    "expires_at": "2026-12-31T23:59:59Z"  // опционально
}

Response:
{
    "api_key": "pk_live_abc123def456...",  // Показывается только один раз!
    "key_id": "key_123",
    "name": "Production API Key",
    "created_at": "2025-12-14T10:00:00Z",
    "expires_at": "2026-12-31T23:59:59Z"
}
```

**GET `/api/v1/auth/api-keys`** (список ключей)
```json
Response:
{
    "keys": [
        {
            "key_id": "key_123",
            "name": "Production API Key",
            "created_at": "2025-12-14T10:00:00Z",
            "expires_at": "2026-12-31T23:59:59Z",
            "last_used_at": "2025-12-14T15:30:00Z",
            "is_active": true
        }
    ]
}
```

**DELETE `/api/v1/auth/api-keys/{key_id}`** (отозвать ключ)

---

#### 3. **Telegram Bot - Telegram ID**

**Для Telegram бота:**
- Аутентификация по Telegram User ID
- Проверка подписи данных от Telegram (webhook secret)
- Связь Telegram ID с пользователем в БД

---

### Хранение паролей:

**Алгоритм:** Argon2id (рекомендуется) или bcrypt

**Требования:**
- Минимум 12 символов
- Salt генерируется автоматически
- Хеш хранится в БД: `password_hash VARCHAR(255)`

**Политика паролей (настраиваемая через веб-интерфейс):**
- Минимум 4 символа (настраиваемо через веб, по умолчанию 4)
- Максимум символов (настраиваемо)
- Требование заглавных букв (настраиваемо)
- Требование строчных букв (настраиваемо)
- Требование цифр (настраиваемо)
- Требование специальных символов (настраиваемо)
- Проверка на утечки (Have I Been Pwned API, опционально, настраиваемо)

**API для управления политикой паролей:**

**GET `/api/v1/settings/password-policy`**
```json
Response:
{
    "password_policy": {
        "min_length": 4,
        "max_length": 128,
        "require_uppercase": false,
        "require_lowercase": false,
        "require_digits": false,
        "require_special": false,
        "check_breaches": false
    }
}
```

**PUT `/api/v1/settings/password-policy`** (только для админов)
```json
Request:
{
    "min_length": 4,
    "max_length": 128,
    "require_uppercase": false,
    "require_lowercase": false,
    "require_digits": false,
    "require_special": false,
    "check_breaches": false
}
```

**API для смены пароля:**

**POST `/api/v1/auth/change-password`**
```json
Request:
{
    "current_password": "old_password",
    "new_password": "new_secure_password"
}
```

**POST `/api/v1/auth/reset-password`** (запрос сброса)
```json
Request:
{
    "email": "user@example.com"
}

Response:
{
    "message": "Если email существует, отправлено письмо с инструкциями"
}
```

**POST `/api/v1/auth/reset-password/confirm`** (подтверждение сброса)
```json
Request:
{
    "token": "reset_token_from_email",
    "new_password": "new_secure_password"
}
```

---

## 🛡️ Авторизация (Authorization)

### Система ролей (RBAC):

#### Роли пользователей:

**По умолчанию все новые пользователи получают роль `user`.**

Роли `vip` и `admin` назначаются только администраторами через веб-интерфейс.

1. **`user`** (обычный пользователь) - **стандартная роль по умолчанию**
   - Загрузка документов (до 20/час)
   - Просмотр своих документов
   - Просмотр результатов анализа
   - Изменение личных настроек

2. **`vip`** (VIP пользователь) - назначается администратором
   - Все права `user`
   - Массовая загрузка документов
   - Увеличенные лимиты (100 загрузок/час)
   - Приоритетная обработка
   - Расширенная статистика

3. **`admin`** (администратор) - назначается администратором
   - Все права `vip`
   - Управление пользователями
   - **Управление настройками системы (все настройки максимального количества функций)**
   - Управление ML моделями
   - Просмотр всех документов
   - Управление компаниями
   - Максимальные лимиты (500 загрузок/час)
   - Назначение ролей пользователям (включая других админов)

**Важно:** При регистрации нового пользователя автоматически присваивается роль `user`. Роли `vip` и `admin` могут быть назначены только существующими администраторами через веб-интерфейс.

**Управление ролями через веб-интерфейс:**

**API endpoints:**

**PUT `/api/v1/users/{user_id}/role`** (только для админов)
```json
Request:
{
    "role": "vip"  // user, vip, admin
}

Response:
{
    "user_id": 123,
    "email": "user@example.com",
    "role": "vip",
    "updated_at": "2025-12-14T10:00:00Z",
    "updated_by": 1  // ID админа, который изменил роль
}
```

**GET `/api/v1/users`** (для админов - список всех пользователей)
```json
Response:
{
    "users": [
        {
            "id": 123,
            "email": "user@example.com",
            "role": "vip",
            "company_id": 456,
            "created_at": "2025-12-01T10:00:00Z",
            "last_login_at": "2025-12-14T09:00:00Z"
        }
    ],
    "total": 100,
    "page": 1,
    "per_page": 20
}
```

**Веб-интерфейс:**
- Раздел "Пользователи" → список пользователей
- Возможность изменить роль пользователя (dropdown: user, vip, admin)
- Фильтрация по ролям
- История изменений ролей

---

### Настройки максимального количества функций системы (только для админов)

**Администраторы имеют доступ к настройкам всех лимитов и ограничений системы:**

**API endpoints:**

**GET `/api/v1/admin/system-limits`** (получить все лимиты)
```json
Response:
{
    "rate_limiting": {
        "user": {
            "document_upload": {"limit": 20, "window": 3600},
            "api_calls": {"limit": 200, "window": 3600},
            "websocket_connections": {"limit": 5}
        },
        "vip": {
            "document_upload": {"limit": 100, "window": 3600},
            "api_calls": {"limit": 1000, "window": 3600},
            "websocket_connections": {"limit": 20},
            "batch_upload": {"limit": 5, "window": 3600}
        },
        "admin": {
            "document_upload": {"limit": 500, "window": 3600},
            "api_calls": {"limit": 5000, "window": 3600},
            "websocket_connections": {"limit": 50},
            "batch_upload": {"limit": 20, "window": 3600}
        }
    },
    "file_limits": {
        "max_file_size_mb": 50,
        "max_batch_files": 50,
        "max_batch_size_mb": 500
    },
    "ai_settings": {
        "retraining_threshold": 10,
        "max_training_examples": 10000
    },
    "other_limits": {
        "max_documents_per_company": null,  // null = без ограничений
        "max_users_per_company": null,
        "max_api_keys_per_user": 10
    }
}
```

**PUT `/api/v1/admin/system-limits`** (обновить лимиты)
```json
Request:
{
    "rate_limiting": {
        "user": {
            "document_upload": {"limit": 25, "window": 3600},
            "api_calls": {"limit": 250, "window": 3600}
        }
    },
    "file_limits": {
        "max_file_size_mb": 100
    }
}
```

**Веб-интерфейс для админов:**
- Раздел "Настройки системы" → "Лимиты и ограничения"
- Настройка rate limiting для каждой роли:
  - Количество загрузок документов в час
  - Количество API запросов в час
  - Количество WebSocket соединений
  - Количество batch запросов в час (для VIP и админов)
- Настройка лимитов файлов:
  - Максимальный размер одного файла
  - Максимальное количество файлов в batch
  - Максимальный размер batch
- Настройка лимитов ИИ:
  - Порог для переобучения модели
  - Максимальное количество примеров для обучения
- Другие системные лимиты:
  - Максимальное количество документов на компанию
  - Максимальное количество пользователей на компанию
  - Максимальное количество API ключей на пользователя
- Валидация значений (min/max)
- Предпросмотр изменений
- История изменений

---

### Проверка прав доступа:

**Декоратор для проверки ролей:**

```python
from functools import wraps
from fastapi import HTTPException, Depends
from fastapi.security import HTTPBearer

security = HTTPBearer()

def require_role(*allowed_roles: str):
    """Декоратор для проверки роли пользователя"""
    def decorator(func):
        @wraps(func)
        async def wrapper(*args, **kwargs):
            # Получаем текущего пользователя из токена
            user = await get_current_user(Depends(security))
            
            if user.role not in allowed_roles:
                raise HTTPException(
                    status_code=403,
                    detail={
                        "error": "INSUFFICIENT_PERMISSIONS",
                        "message": f"Требуется одна из ролей: {', '.join(allowed_roles)}",
                        "user_role": user.role,
                        "required_roles": list(allowed_roles)
                    }
                )
            
            return await func(*args, **kwargs, current_user=user)
        return wrapper
    return decorator

# Использование:
@router.post("/api/v1/documents/batch/upload")
@require_role("vip", "admin")
async def upload_batch(...):
    ...
```

---

### Проверка владения ресурсом:

**Пользователь может видеть только свои документы (или документы своей компании):**

```python
async def check_document_access(
    document_id: int,
    user: User,
    require_ownership: bool = False
) -> Document:
    """Проверка доступа к документу"""
    document = await db.get_document(document_id)
    
    if not document:
        raise HTTPException(status_code=404, detail="Документ не найден")
    
    # Админы видят все
    if user.role == "admin":
        return document
    
    # Проверка принадлежности компании
    if document.company_id != user.company_id:
        raise HTTPException(
            status_code=403,
            detail="Нет доступа к этому документу"
        )
    
    # Если требуется владение, проверяем user_id
    if require_ownership and document.user_id != user.id:
        raise HTTPException(
            status_code=403,
            detail="Нет доступа к этому документу"
        )
    
    return document
```

---

## 🔒 Защита данных

### 1. Шифрование данных в покое (At Rest)

**Чувствительные данные в БД:**
- Пароли - хешируются (Argon2id/bcrypt)
- API ключи - хешируются (SHA-256)
- Персональные данные - опциональное шифрование (AES-256)

**Файлы:**
- PDF файлы хранятся в открытом виде (необходимы для анализа)
- Опционально: шифрование на уровне файловой системы (LUKS/dm-crypt)

---

### 2. Шифрование данных в передаче (In Transit)

**TLS/SSL:**
- Обязательное использование HTTPS для всех соединений
- Минимум TLS 1.2 (рекомендуется TLS 1.3)
- Валидные SSL сертификаты (Let's Encrypt или коммерческие)

**Соединения с БД:**
- PostgreSQL: SSL соединение
- Redis: TLS опционально (для production)

---

### 3. Защита от SQL Injection

**Параметризованные запросы:**
```python
# ✅ Правильно
await db.execute(
    "SELECT * FROM documents WHERE user_id = $1 AND company_id = $2",
    user_id, company_id
)

# ❌ Неправильно
await db.execute(
    f"SELECT * FROM documents WHERE user_id = {user_id}"
)
```

**ORM (SQLAlchemy):**
- Использование ORM методов вместо сырых SQL
- Автоматическая экранировка параметров

---

### 4. Защита от XSS (Cross-Site Scripting)

**Входные данные:**
- Валидация и санитизация всех пользовательских данных
- Экранирование HTML в выводе
- Content Security Policy (CSP) заголовки

**Пример:**
```python
from markupsafe import escape

# Экранирование пользовательского ввода
safe_username = escape(user_input)
```

---

### 5. Защита от CSRF (Cross-Site Request Forgery)

**Для веб-интерфейса:**
- CSRF токены для форм
- SameSite cookies
- Проверка Origin/Referer заголовков

**Для API:**
- CSRF не критично (используется Bearer токены)
- Но можно добавить для дополнительной защиты

---

### 6. Защита загрузки файлов

**Валидация файлов:**

```python
ALLOWED_MIME_TYPES = ["application/pdf"]
MAX_FILE_SIZE = 50 * 1024 * 1024  # 50 MB

async def validate_uploaded_file(file: UploadFile):
    """Валидация загружаемого файла"""
    
    # Проверка размера
    if file.size > MAX_FILE_SIZE:
        raise HTTPException(
            status_code=400,
            detail=f"Файл слишком большой. Максимум: {MAX_FILE_SIZE / 1024 / 1024}MB"
        )
    
    # Проверка MIME типа
    if file.content_type not in ALLOWED_MIME_TYPES:
        raise HTTPException(
            status_code=400,
            detail=f"Недопустимый тип файла. Разрешены: {ALLOWED_MIME_TYPES}"
        )
    
    # Проверка расширения
    if not file.filename.lower().endswith('.pdf'):
        raise HTTPException(
            status_code=400,
            detail="Файл должен иметь расширение .pdf"
        )
    
    # Проверка содержимого (магические байты)
    content = await file.read(1024)
    await file.seek(0)  # Возвращаем указатель
    
    if not content.startswith(b'%PDF'):
        raise HTTPException(
            status_code=400,
            detail="Файл не является валидным PDF"
        )
    
    # Проверка на вредоносное содержимое (опционально)
    # Можно использовать антивирус или sandbox
    
    return True
```

**Ограничения:**
- Максимальный размер файла: 50MB (настраиваемо)
- Только PDF файлы
- Проверка магических байтов
- Сканирование на вирусы (опционально)

---

### 7. Rate Limiting (уже описано в API_ARCHITECTURE.md)

**Дополнительные меры:**
- Rate limiting по IP адресу (для защиты от DDoS)
- Rate limiting по пользователю (уже реализовано)
- Exponential backoff при превышении лимитов

---

## 🔑 Управление секретами

### Хранение секретов:

**Переменные окружения (.env):**
```bash
# JWT
JWT_SECRET_KEY=your-secret-key-min-32-chars
JWT_ALGORITHM=HS256

# Database
DB_PASSWORD=secure-db-password

# Redis
REDIS_PASSWORD=secure-redis-password

# External APIs (если есть)
EXTERNAL_API_KEY=...
```

**Рекомендации:**
- Никогда не коммитить `.env` в Git
- Использовать `.env.example` с примерами (без реальных значений)
- В production использовать секреты из безопасного хранилища (HashiCorp Vault, AWS Secrets Manager и т.д.)
- Ротация секретов регулярно (особенно JWT_SECRET_KEY)

---

## 📝 Логирование и аудит

### Безопасное логирование:

**Что логировать:**
- Попытки входа (успешные и неуспешные)
- Изменение паролей
- Создание/отзыв API ключей
- Изменение настроек системы (admin действия)
- Доступ к чувствительным данным
- Ошибки безопасности (403, 401)

**Что НЕ логировать:**
- Пароли (даже хеши)
- Полные API ключи
- Персональные данные (или в замаскированном виде)

**Пример безопасного логирования:**
```python
logger.info(
    "User login attempt",
    extra={
        "user_id": user.id,
        "email": user.email,  # Можно, но лучше замаскировать
        "ip_address": request.client.host,
        "success": True,
        "timestamp": datetime.utcnow().isoformat()
    }
)

# Для API ключей - только префикс
logger.info(
    "API key used",
    extra={
        "key_id": api_key.id,
        "key_prefix": api_key.key[:8] + "...",  # Только первые 8 символов
        "user_id": user.id
    }
)
```

---

## 🚨 Обработка инцидентов безопасности

### Процедуры при компрометации:

1. **Компрометация аккаунта:**
   - Немедленная блокировка аккаунта
   - Отзыв всех токенов и API ключей
   - Уведомление пользователя
   - Принудительная смена пароля

2. **Утечка API ключа:**
   - Немедленный отзыв ключа
   - Уведомление пользователя
   - Анализ логов на подозрительную активность

3. **SQL Injection попытка:**
   - Блокировка IP адреса
   - Логирование попытки
   - Алерт администраторам

---

## 🔍 Безопасность API

### Заголовки безопасности:

**HTTP Security Headers:**
```
X-Content-Type-Options: nosniff
X-Frame-Options: DENY
X-XSS-Protection: 1; mode=block
Strict-Transport-Security: max-age=31536000; includeSubDomains
Content-Security-Policy: default-src 'self'
Referrer-Policy: strict-origin-when-cross-origin
Permissions-Policy: geolocation=(), microphone=(), camera=()
```

**CORS (Cross-Origin Resource Sharing):**
```python
from fastapi.middleware.cors import CORSMiddleware

app.add_middleware(
    CORSMiddleware,
    allow_origins=["https://yourdomain.com"],  # Только разрешенные домены
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
    max_age=3600
)
```

---

## 🛡️ Защита от атак

### 1. DDoS защита

**Меры:**
- Rate limiting на уровне приложения
- Rate limiting на уровне Nginx/Reverse Proxy
- Использование CDN (Cloudflare, AWS CloudFront)
- Ограничение соединений с одного IP

---

### 2. Brute Force защита

**Защита от перебора паролей:**
- Ограничение попыток входа (5 попыток за 15 минут)
- Временная блокировка аккаунта после неудачных попыток
- CAPTCHA после нескольких неудачных попыток (опционально)

**Реализация:**
```python
MAX_LOGIN_ATTEMPTS = 5
LOCKOUT_DURATION = 900  # 15 минут

async def check_login_attempts(email: str) -> bool:
    """Проверка количества попыток входа"""
    key = f"login_attempts:{email}"
    attempts = await redis_client.get(key)
    
    if attempts and int(attempts) >= MAX_LOGIN_ATTEMPTS:
        ttl = await redis_client.ttl(key)
        raise HTTPException(
            status_code=429,
            detail={
                "error": "TOO_MANY_ATTEMPTS",
                "message": "Слишком много неудачных попыток входа",
                "retry_after": ttl
            }
        )
    
    return True

async def record_failed_login(email: str):
    """Запись неудачной попытки входа"""
    key = f"login_attempts:{email}"
    attempts = await redis_client.incr(key)
    
    if attempts == 1:
        await redis_client.expire(key, LOCKOUT_DURATION)
```

---

### 3. Защита от enumeration атак

**Не раскрывать информацию о существовании пользователей:**

```python
# ❌ Плохо - раскрывает существование email
if not user:
    raise HTTPException(status_code=404, detail="Пользователь не найден")

# ✅ Хорошо - одинаковый ответ для существующих и несуществующих
if not user or not verify_password(password, user.password_hash):
    raise HTTPException(
        status_code=401,
        detail="Неверный email или пароль"  # Не указываем что именно неверно
    )
```

---

## 📊 Мониторинг безопасности

### Метрики для отслеживания:

1. **Неудачные попытки входа** - количество по времени
2. **Блокировки аккаунтов** - количество и причины
3. **Подозрительная активность** - необычные паттерны запросов
4. **Rate limit превышения** - частота и источники
5. **Изменения прав доступа** - кто и когда изменил роли

### Алерты:

- Критичные: множественные неудачные попытки входа, SQL injection попытки
- Важные: превышение rate limits, подозрительные паттерны доступа
- Информационные: успешные входы администраторов, изменения настроек

---

## ✅ Резюме решений

### Аутентификация:
- ✅ **JWT токены** для веб-интерфейса (Access + Refresh)
- ✅ **API ключи** для программного доступа
- ✅ **Telegram ID** для Telegram бота
- ✅ **Argon2id/bcrypt** для хеширования паролей
- ✅ Политика паролей (настраиваемая)

### Авторизация:
- ✅ **RBAC** с ролями: user, vip, admin
- ✅ Проверка прав доступа на уровне API
- ✅ Изоляция данных по компаниям

### Защита данных:
- ✅ **TLS/HTTPS** для всех соединений
- ✅ Параметризованные SQL запросы
- ✅ Валидация и санитизация входных данных
- ✅ Защита от XSS, CSRF
- ✅ Безопасная загрузка файлов

### Безопасность API:
- ✅ Rate limiting по пользователю и IP
- ✅ Security headers
- ✅ CORS настройки
- ✅ Защита от brute force

### Управление секретами:
- ✅ Переменные окружения (.env)
- ✅ Никогда не коммитить секреты
- ✅ Ротация секретов

### Мониторинг:
- ✅ Логирование событий безопасности
- ✅ Метрики и алерты
- ✅ Аудит действий администраторов

### Управление через веб-интерфейс:
- ✅ **Назначение ролей пользователям** (только для админов)
- ✅ **Настройка политики паролей** (только для админов)
  - Минимальный размер пароля (от 4 символов)
  - Максимальный размер пароля
  - Требования к сложности пароля
- ✅ **Настройки максимального количества функций системы** (только для админов)
  - Максимальное количество загрузок в час для каждой роли
  - Максимальное количество API запросов
  - Максимальное количество файлов в batch
  - Максимальный размер файла
  - Максимальное количество WebSocket соединений
  - И другие лимиты системы

---

**Следующий шаг:** Мониторинг и логирование (пункт 3).

