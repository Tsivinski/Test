# STAGE_3_API.md - Этап 3: Базовые API endpoints

**Дата создания:** 2025-12-14  
**Статус:** Детальный план реализации  
**Приоритет:** Критично

---

## Цель этапа

Реализовать базовые API endpoints: настройка FastAPI, обработка ошибок, валидация, CRUD для users/companies/settings, кэширование, batch processing, разметка документов, аналитика, управление ролями, политика паролей, admin API.

---

## Обзор задач

- **Задача 3.1:** Настройка FastAPI приложения
- **Задача 3.2:** Реализация обработки ошибок API
- **Задача 3.3:** Реализация валидации данных (Pydantic схемы)
- **Задача 3.4:** Реализация CRUD для users (API)
- **Задача 3.5:** Реализация CRUD для companies (API)
- **Задача 3.6:** Реализация endpoints для настроек (API)
- **Задача 3.7:** Реализация системы кэширования
- **Задача 3.8:** Реализация Batch Processing API
- **Задача 3.9:** Реализация endpoints для разметки документов
- **Задача 3.10:** Реализация Analytics API
- **Задача 3.11:** Реализация управления ролями пользователей
- **Задача 3.12:** Реализация политики паролей
- **Задача 3.13:** Реализация Admin API для системных лимитов
- **Задача 3.14:** Реализация Correlation ID для трассировки запросов

**Общее время:** ~40-45 часов

---

## Задача 3.1: Настройка FastAPI приложения

### Цель
Создать и настроить основное FastAPI приложение с CORS, middleware и роутерами.

### Детальные шаги

#### 1. Создание main.py

Создать файл `backend/src/main.py`:

```python
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from src.api.v1.auth.routes import router as auth_router
from src.api.v1.users.routes import router as users_router
from src.api.v1.companies.routes import router as companies_router
from src.api.v1.settings.routes import router as settings_router
from src.middleware.rate_limiter import rate_limit_middleware

app = FastAPI(
    title="PDF Check Auth API",
    description="API для проверки подлинности чеков",
    version="1.0.0"
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],  # Frontend URL
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Trusted Host
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["*"])

# Rate Limiting
app.middleware("http")(rate_limit_middleware)

# Роутеры
app.include_router(auth_router, prefix="/api/v1")
app.include_router(users_router, prefix="/api/v1")
app.include_router(companies_router, prefix="/api/v1")
app.include_router(settings_router, prefix="/api/v1")

@app.get("/")
async def root():
    return {"message": "PDF Check Auth API"}

@app.get("/health")
async def health():
    return {"status": "healthy"}
```

### Критерии готовности

- [ ] FastAPI приложение создано
- [ ] CORS настроен
- [ ] Middleware подключены
- [ ] Роутеры зарегистрированы
- [ ] Приложение запускается

---

## Задача 3.2: Реализация обработки ошибок API

### Цель
Создать единую систему обработки ошибок API согласно `API_ERRORS.md`.

### Детальные шаги

#### 1. Создание классов исключений

Создать файл `backend/src/api/exceptions.py`:

```python
from fastapi import HTTPException, status

class APIError(HTTPException):
    """Базовый класс для API ошибок"""
    def __init__(self, status_code: int, error_code: str, message: str, details: dict = None):
        super().__init__(
            status_code=status_code,
            detail={
                "error_code": error_code,
                "message": message,
                "details": details or {}
            }
        )

class ValidationError(APIError):
    def __init__(self, message: str, details: dict = None):
        super().__init__(status.HTTP_400_BAD_REQUEST, "VALIDATION_ERROR", message, details)

class AuthenticationError(APIError):
    def __init__(self, message: str = "Authentication required"):
        super().__init__(status.HTTP_401_UNAUTHORIZED, "AUTHENTICATION_ERROR", message)

class AuthorizationError(APIError):
    def __init__(self, message: str = "Access denied"):
        super().__init__(status.HTTP_403_FORBIDDEN, "AUTHORIZATION_ERROR", message)
```

#### 2. Создание обработчиков исключений

Добавить в `main.py`:

```python
from fastapi.exceptions import RequestValidationError
from src.api.exceptions import APIError

@app.exception_handler(APIError)
async def api_error_handler(request, exc):
    return JSONResponse(
        status_code=exc.status_code,
        content=exc.detail
    )
```

### Критерии готовности

- [ ] Классы исключений созданы
- [ ] Обработчики исключений настроены
- [ ] Стандартный формат ошибок работает

---

## Задача 3.3: Реализация валидации данных (Pydantic схемы)

### Цель
Создать Pydantic схемы для всех моделей и API endpoints.

### Детальные шаги

#### 1. Создание базовых схем

Создать файлы схем для каждой модели согласно архитектуре.

#### 2. Валидация данных

Использовать Pydantic для валидации всех входных данных.

### Критерии готовности

- [ ] Схемы для всех моделей созданы
- [ ] Валидация работает
- [ ] Тесты проходят

---

## Задача 3.4: Реализация CRUD для users (API)

### Цель
Создать API endpoints для управления пользователями.

### Детальные шаги

#### 1. Создание endpoints

Создать endpoints:
- `GET /api/v1/users/me` - текущий пользователь
- `PUT /api/v1/users/me` - обновление профиля
- `GET /api/v1/users` - список (только admin)
- `PUT /api/v1/users/{user_id}` - обновление (только admin)

### Критерии готовности

- [ ] Все endpoints созданы
- [ ] Проверка прав доступа работает
- [ ] Тесты проходят

---

## Задача 3.5: Реализация CRUD для companies (API)

### Цель
Создать API endpoints для управления компаниями.

### Детальные шаги

#### 1. Создание endpoints

Создать endpoints:
- `GET /api/v1/companies/me` - текущая компания
- `PUT /api/v1/companies/me` - обновление (только admin компании)

### Критерии готовности

- [ ] Endpoints созданы
- [ ] Тесты проходят

---

## Задача 3.6: Реализация endpoints для настроек (API)

### Цель
Создать API endpoints для управления настройками системы.

### Детальные шаги

#### 1. Создание endpoints

Создать endpoints:
- `GET /api/v1/settings/ai` - получить настройки AI
- `PUT /api/v1/settings/ai/{category}` - обновить настройки (только admin)
- `GET /api/v1/settings/system` - системные настройки
- `PUT /api/v1/settings/system` - обновить (только admin)
- `GET /api/v1/settings/rate-limiting` - rate limiting настройки
- `PUT /api/v1/settings/rate-limiting` - обновить (только admin)

### Критерии готовности

- [ ] Все endpoints созданы
- [ ] Тесты проходят

---

## Задача 3.7: Реализация системы кэширования

### Цель
Реализовать двухуровневое кэширование (Redis + in-memory) согласно `CACHING_STRATEGY.md`.

### Детальные шаги

#### 1. Создание CacheManager

Создать файл `backend/src/utils/cache_manager.py`:

```python
from typing import Optional, Any
import json
import redis
from functools import wraps

class CacheManager:
    def __init__(self, redis_client: redis.Redis):
        self.redis = redis_client
        self.memory_cache = {}  # In-memory кэш
    
    def get(self, key: str) -> Optional[Any]:
        # Проверка in-memory кэша
        if key in self.memory_cache:
            return self.memory_cache[key]
        
        # Проверка Redis
        value = self.redis.get(key)
        if value:
            data = json.loads(value)
            # Сохранить в memory cache
            self.memory_cache[key] = data
            return data
        return None
    
    def set(self, key: str, value: Any, ttl: int = 3600):
        # Сохранение в Redis
        self.redis.setex(key, ttl, json.dumps(value))
        # Сохранение в memory cache
        self.memory_cache[key] = value
    
    def invalidate(self, key: str):
        self.redis.delete(key)
        self.memory_cache.pop(key, None)
```

#### 2. Интеграция с API

Использовать CacheManager в endpoints для кэширования результатов.

### Критерии готовности

- [ ] CacheManager создан
- [ ] Двухуровневое кэширование работает
- [ ] TTL управление работает
- [ ] Инвалидация работает

---

## Задача 3.8: Реализация Batch Processing API

### Цель
Реализовать API для массовой обработки документов (только VIP/admin).

### Детальные шаги

#### 1. Создание endpoints

Создать endpoints:
- `POST /api/v1/documents/batch/upload` - массовая загрузка
- `GET /api/v1/documents/batch/{batch_id}/status` - статус
- `GET /api/v1/documents/batch/{batch_id}/results` - результаты

#### 2. Проверка ролей

Реализовать проверку роли (VIP или admin), для обычных пользователей возвращать 403 с информативным сообщением.

#### 3. WebSocket для real-time обновлений

Реализовать WebSocket endpoint для обновлений статуса batch job.

### Критерии готовности

- [ ] Endpoints созданы
- [ ] Проверка ролей работает
- [ ] WebSocket работает
- [ ] Тесты проходят

---

## Задача 3.9: Реализация endpoints для разметки документов

### Цель
Создать API для разметки документов для обучения моделей.

### Детальные шаги

#### 1. Создание endpoint

Создать endpoint:
- `POST /api/v1/checks/{check_id}/label` - разметка чека

#### 2. Реализация логики

Создавать записи в `document_labels` и `training_data`.

### Критерии готовности

- [ ] Endpoint создан
- [ ] Разметка сохраняется в БД
- [ ] Тесты проходят

---

## Задача 3.10: Реализация Analytics API

### Цель
Создать API для получения аналитики и статистики.

### Детальные шаги

#### 1. Создание endpoint

Создать endpoint:
- `GET /api/v1/analytics/overview` - общая аналитика

#### 2. Реализация агрегации

Реализовать агрегацию данных по документам, статусам, банкам, временным метрикам.

#### 3. Кэширование результатов

Использовать CacheManager для кэширования результатов аналитики.

### Критерии готовности

- [ ] Endpoint создан
- [ ] Агрегация работает
- [ ] Кэширование работает
- [ ] Тесты проходят

---

## Задача 3.11: Реализация управления ролями пользователей

### Цель
Создать API для изменения ролей пользователей (только admin).

### Детальные шаги

#### 1. Создание endpoint

Создать endpoint:
- `PUT /api/v1/users/{user_id}/role` - изменение роли

#### 2. Реализация логики

Проверка прав доступа, валидация роли, обновление в БД, логирование в audit_logs.

### Критерии готовности

- [ ] Endpoint создан
- [ ] Проверка прав работает
- [ ] Логирование работает
- [ ] Тесты проходят

---

## Задача 3.12: Реализация политики паролей

### Цель
Создать API для управления политикой паролей.

### Детальные шаги

#### 1. Создание endpoints

Создать endpoints:
- `GET /api/v1/settings/password-policy` - получить политику
- `PUT /api/v1/settings/password-policy` - обновить политику (только admin)

#### 2. Применение политики

Использовать политику при регистрации и смене пароля.

### Критерии готовности

- [ ] Endpoints созданы
- [ ] Политика применяется
- [ ] Тесты проходят

---

## Задача 3.13: Реализация Admin API для системных лимитов

### Цель
Создать API для управления системными лимитами (только admin).

### Детальные шаги

#### 1. Создание endpoints

Создать endpoints:
- `GET /api/v1/admin/system-limits` - получить лимиты
- `PUT /api/v1/admin/system-limits` - обновить лимиты (только admin)

### Критерии готовности

- [ ] Endpoints созданы
- [ ] Тесты проходят

---



## Задача 3.14: Реализация Correlation ID для трассировки запросов

### Цель
Реализовать Correlation ID middleware для трассировки запросов через всю систему согласно `MONITORING_ARCHITECTURE.md`.

### Детальные шаги

#### 1. Создание Correlation ID middleware

Создать файл `backend/src/middleware/correlation_id.py`:
- Middleware для генерации/получения correlation_id
- Генерация UUID для каждого нового запроса
- Извлечение correlation_id из заголовка `X-Correlation-ID` если присутствует
- Добавление correlation_id в заголовки ответа

#### 2. Интеграция с structlog

Интегрировать correlation_id в структурированное логирование:
- Автоматическое добавление correlation_id во все логи
- Использование contextvars для хранения correlation_id в контексте запроса

#### 3. Сохранение в контексте Celery задач

Реализовать передачу correlation_id в Celery задачи:
- Сохранение correlation_id при создании задачи
- Восстановление correlation_id в контексте выполнения задачи
- Добавление correlation_id в логи Celery задач

#### 4. Интеграция с FastAPI

Добавить Correlation ID middleware в FastAPI приложение:
- Регистрация middleware в `main.py`
- Обеспечение доступности correlation_id во всех endpoints

#### 5. Тестирование

Создать тесты для проверки:
- Генерация correlation_id для новых запросов
- Передача correlation_id через заголовки
- Сохранение correlation_id в логах
- Передача correlation_id в Celery задачи

### Критерии готовности

- [ ] Correlation ID middleware создан
- [ ] Интеграция с structlog работает
- [ ] Передача в Celery задачи работает
- [ ] Middleware зарегистрирован в FastAPI
- [ ] Тесты проходят

---
## Итоговая проверка этапа 3

### Чеклист готовности

- [ ] Задача 3.1: FastAPI приложение настроено
- [ ] Задача 3.2: Обработка ошибок работает
- [ ] Задача 3.3: Валидация данных работает
- [ ] Задача 3.4: CRUD для users работает
- [ ] Задача 3.5: CRUD для companies работает
- [ ] Задача 3.6: Endpoints для настроек работают
- [ ] Задача 3.7: Система кэширования работает
- [ ] Задача 3.8: Batch Processing API работает
- [ ] Задача 3.9: Endpoints для разметки работают
- [ ] Задача 3.10: Analytics API работает
- [ ] Задача 3.11: Управление ролями работает
- [ ] Задача 3.12: Политика паролей работает
- [ ] Задача 3.13: Admin API работает
- [ ] Задача 3.14: Correlation ID работает

---

**Этап 3 завершен! ✅**

Все базовые API endpoints реализованы.

**Следующий этап:** Этап 4 - Обработка файлов
