# API_ERRORS.md - Формат ошибок API

**Дата:** 2025-12-14  
**Статус:** Детальное проектирование

---

## 🎯 Цель документа

Определить единый формат ошибок API для системы PDF Check Auth: структура ответа об ошибке, коды ошибок, категории ошибок, обработка на клиенте.

---

## 📋 Общий формат ошибки

### Стандартный формат JSON:

```json
{
    "error": {
        "code": "DOCUMENT_NOT_FOUND",
        "message": "Документ с ID 'doc_12345' не найден",
        "details": {
            "document_id": "doc_12345",
            "reason": "Документ был удален или не существует"
        },
        "type": "NotFoundError",
        "timestamp": "2025-01-15T10:30:25Z",
        "request_id": "req_abc123def456",
        "path": "/api/v1/documents/doc_12345"
    }
}
```

### Поля ошибки:

- `code` - Код ошибки (строка, уникальный идентификатор)
- `message` - Сообщение об ошибке (человекочитаемое, на русском языке)
- `details` - Дополнительные детали (опционально, объект)
- `type` - Тип ошибки (класс ошибки)
- `timestamp` - Время возникновения ошибки (ISO 8601)
- `request_id` - ID запроса для трассировки
- `path` - Путь API endpoint, где произошла ошибка

---

## 🔢 HTTP коды статусов

### Используемые коды:

| Код | Название | Использование |
|-----|----------|---------------|
| 200 | OK | Успешный запрос |
| 201 | Created | Ресурс создан |
| 202 | Accepted | Запрос принят к обработке (асинхронно) |
| 400 | Bad Request | Некорректный запрос (валидация) |
| 401 | Unauthorized | Не авторизован |
| 403 | Forbidden | Доступ запрещен |
| 404 | Not Found | Ресурс не найден |
| 409 | Conflict | Конфликт (дубликат, состояние) |
| 422 | Unprocessable Entity | Необрабатываемая сущность (валидация данных) |
| 429 | Too Many Requests | Превышен лимит запросов |
| 500 | Internal Server Error | Внутренняя ошибка сервера |
| 502 | Bad Gateway | Ошибка внешнего сервиса |
| 503 | Service Unavailable | Сервис недоступен |

---

## 📚 Категории ошибок

### 1. Ошибки валидации (400, 422)

**Коды:**
- `VALIDATION_ERROR` - Общая ошибка валидации
- `INVALID_FILE_FORMAT` - Неподдерживаемый формат файла
- `FILE_TOO_LARGE` - Файл слишком большой
- `MISSING_REQUIRED_FIELD` - Отсутствует обязательное поле
- `INVALID_FIELD_VALUE` - Некорректное значение поля
- `INVALID_EMAIL` - Некорректный email
- `INVALID_PASSWORD` - Пароль не соответствует требованиям

**Пример:**
```json
{
    "error": {
        "code": "VALIDATION_ERROR",
        "message": "Ошибка валидации данных",
        "details": {
            "fields": {
                "email": ["Email должен быть корректным адресом"],
                "password": ["Пароль должен содержать минимум 4 символа"]
            }
        },
        "type": "ValidationError",
        "timestamp": "2025-01-15T10:30:25Z",
        "request_id": "req_abc123def456",
        "path": "/api/v1/auth/register"
    }
}
```

---

### 2. Ошибки аутентификации (401)

**Коды:**
- `UNAUTHORIZED` - Не авторизован
- `INVALID_CREDENTIALS` - Неверные учетные данные
- `TOKEN_EXPIRED` - Токен истек
- `TOKEN_INVALID` - Невалидный токен
- `TOKEN_MISSING` - Токен отсутствует
- `API_KEY_INVALID` - Невалидный API ключ
- `API_KEY_EXPIRED` - API ключ истек

**Пример:**
```json
{
    "error": {
        "code": "TOKEN_EXPIRED",
        "message": "Токен доступа истек. Пожалуйста, обновите токен.",
        "details": {
            "expired_at": "2025-01-15T10:00:00Z",
            "refresh_token_available": true
        },
        "type": "AuthenticationError",
        "timestamp": "2025-01-15T10:30:25Z",
        "request_id": "req_abc123def456",
        "path": "/api/v1/documents"
    }
}
```

---

### 3. Ошибки авторизации (403)

**Коды:**
- `FORBIDDEN` - Доступ запрещен
- `INSUFFICIENT_PERMISSIONS` - Недостаточно прав
- `ROLE_REQUIRED` - Требуется определенная роль
- `BATCH_PROCESSING_FORBIDDEN` - Batch processing доступен только для VIP
- `RESOURCE_ACCESS_DENIED` - Доступ к ресурсу запрещен
- `USER_BLOCKED` - Пользователь заблокирован

**Пример:**
```json
{
    "error": {
        "code": "BATCH_PROCESSING_FORBIDDEN",
        "message": "Массовая загрузка документов доступна только для VIP пользователей",
        "details": {
            "current_role": "user",
            "required_role": "vip",
            "upgrade_info": "Для доступа к массовой загрузке необходимо получить VIP статус"
        },
        "type": "AuthorizationError",
        "timestamp": "2025-01-15T10:30:25Z",
        "request_id": "req_abc123def456",
        "path": "/api/v1/documents/batch"
    }
}
```

---

### 4. Ошибки "Не найдено" (404)

**Коды:**
- `NOT_FOUND` - Ресурс не найден
- `DOCUMENT_NOT_FOUND` - Документ не найден
- `USER_NOT_FOUND` - Пользователь не найден
- `COMPANY_NOT_FOUND` - Компания не найдена
- `MODEL_NOT_FOUND` - Модель не найдена
- `TEMPLATE_NOT_FOUND` - Шаблон не найден
- `EXPORT_NOT_FOUND` - Экспорт не найден

**Пример:**
```json
{
    "error": {
        "code": "DOCUMENT_NOT_FOUND",
        "message": "Документ с ID 'doc_12345' не найден",
        "details": {
            "document_id": "doc_12345",
            "reason": "Документ был удален или не существует"
        },
        "type": "NotFoundError",
        "timestamp": "2025-01-15T10:30:25Z",
        "request_id": "req_abc123def456",
        "path": "/api/v1/documents/doc_12345"
    }
}
```

---

### 5. Ошибки конфликта (409)

**Коды:**
- `CONFLICT` - Конфликт
- `DUPLICATE_EMAIL` - Email уже используется
- `DUPLICATE_TELEGRAM_ID` - Telegram ID уже связан
- `DOCUMENT_ALREADY_PROCESSING` - Документ уже обрабатывается
- `RESOURCE_EXISTS` - Ресурс уже существует

**Пример:**
```json
{
    "error": {
        "code": "DUPLICATE_EMAIL",
        "message": "Пользователь с таким email уже существует",
        "details": {
            "email": "user@example.com",
            "suggestion": "Используйте другой email или войдите в существующий аккаунт"
        },
        "type": "ConflictError",
        "timestamp": "2025-01-15T10:30:25Z",
        "request_id": "req_abc123def456",
        "path": "/api/v1/auth/register"
    }
}
```

---

### 6. Ошибки rate limiting (429)

**Коды:**
- `RATE_LIMIT_EXCEEDED` - Превышен лимит запросов
- `DOCUMENT_UPLOAD_LIMIT_EXCEEDED` - Превышен лимит загрузки документов
- `API_CALL_LIMIT_EXCEEDED` - Превышен лимит API вызовов

**Пример:**
```json
{
    "error": {
        "code": "RATE_LIMIT_EXCEEDED",
        "message": "Превышен лимит запросов. Попробуйте позже.",
        "details": {
            "limit": 20,
            "remaining": 0,
            "reset_at": "2025-01-15T11:00:00Z",
            "retry_after_seconds": 1800
        },
        "type": "RateLimitError",
        "timestamp": "2025-01-15T10:30:25Z",
        "request_id": "req_abc123def456",
        "path": "/api/v1/documents/upload"
    }
}
```

---

### 7. Ошибки обработки документов (422, 500)

**Коды:**
- `DOCUMENT_PROCESSING_FAILED` - Ошибка обработки документа
- `OCR_FAILED` - Ошибка OCR
- `ML_INFERENCE_FAILED` - Ошибка ML инференса
- `FILE_CORRUPTED` - Файл поврежден
- `UNSUPPORTED_FILE_TYPE` - Неподдерживаемый тип файла
- `EXTRACTION_FAILED` - Ошибка извлечения данных
- `VISUAL_ANALYSIS_FAILED` - Ошибка визуального анализа

**Пример:**
```json
{
    "error": {
        "code": "DOCUMENT_PROCESSING_FAILED",
        "message": "Не удалось обработать документ",
        "details": {
            "document_id": "doc_12345",
            "stage": "visual_analysis",
            "reason": "Не удалось извлечь изображение из PDF",
            "retryable": true,
            "suggestion": "Попробуйте загрузить документ снова"
        },
        "type": "ProcessingError",
        "timestamp": "2025-01-15T10:30:25Z",
        "request_id": "req_abc123def456",
        "path": "/api/v1/documents/doc_12345/process"
    }
}
```

---

### 8. Ошибки сервера (500, 502, 503)

**Коды:**
- `INTERNAL_SERVER_ERROR` - Внутренняя ошибка сервера
- `DATABASE_ERROR` - Ошибка базы данных
- `EXTERNAL_SERVICE_ERROR` - Ошибка внешнего сервиса
- `SERVICE_UNAVAILABLE` - Сервис недоступен
- `MODEL_LOADING_FAILED` - Ошибка загрузки модели

**Пример:**
```json
{
    "error": {
        "code": "INTERNAL_SERVER_ERROR",
        "message": "Произошла внутренняя ошибка сервера",
        "details": {
            "error_id": "err_xyz789",
            "support_contact": "support@example.com"
        },
        "type": "ServerError",
        "timestamp": "2025-01-15T10:30:25Z",
        "request_id": "req_abc123def456",
        "path": "/api/v1/documents/upload"
    }
}
```

---

## 🔧 Реализация обработки ошибок

### Базовый класс исключений:

```python
# Псевдокод
class APIError(Exception):
    """Базовый класс для всех API ошибок"""
    
    def __init__(
        self,
        code: str,
        message: str,
        status_code: int = 400,
        details: dict = None,
        request_id: str = None,
        path: str = None
    ):
        self.code = code
        self.message = message
        self.status_code = status_code
        self.details = details or {}
        self.request_id = request_id
        self.path = path
        self.timestamp = datetime.utcnow().isoformat()
        self.type = self.__class__.__name__
    
    def to_dict(self):
        return {
            "error": {
                "code": self.code,
                "message": self.message,
                "details": self.details,
                "type": self.type,
                "timestamp": self.timestamp,
                "request_id": self.request_id,
                "path": self.path
            }
        }


class ValidationError(APIError):
    """Ошибка валидации"""
    def __init__(self, message: str, fields: dict = None, **kwargs):
        super().__init__(
            code="VALIDATION_ERROR",
            message=message,
            status_code=422,
            details={"fields": fields or {}},
            **kwargs
        )


class NotFoundError(APIError):
    """Ресурс не найден"""
    def __init__(self, resource_type: str, resource_id: str, **kwargs):
        super().__init__(
            code=f"{resource_type.upper()}_NOT_FOUND",
            message=f"{resource_type} с ID '{resource_id}' не найден",
            status_code=404,
            details={"resource_id": resource_id},
            **kwargs
        )


class AuthenticationError(APIError):
    """Ошибка аутентификации"""
    def __init__(self, code: str, message: str, **kwargs):
        super().__init__(
            code=code,
            message=message,
            status_code=401,
            **kwargs
        )


class AuthorizationError(APIError):
    """Ошибка авторизации"""
    def __init__(self, code: str, message: str, **kwargs):
        super().__init__(
            code=code,
            message=message,
            status_code=403,
            **kwargs
        )


class RateLimitError(APIError):
    """Превышен лимит запросов"""
    def __init__(self, limit: int, remaining: int, reset_at: datetime, **kwargs):
        super().__init__(
            code="RATE_LIMIT_EXCEEDED",
            message="Превышен лимит запросов. Попробуйте позже.",
            status_code=429,
            details={
                "limit": limit,
                "remaining": remaining,
                "reset_at": reset_at.isoformat(),
                "retry_after_seconds": int((reset_at - datetime.utcnow()).total_seconds())
            },
            **kwargs
        )


class ConflictError(APIError):
    """Конфликт"""
    def __init__(self, code: str, message: str, **kwargs):
        super().__init__(
            code=code,
            message=message,
            status_code=409,
            **kwargs
        )


class ProcessingError(APIError):
    """Ошибка обработки"""
    def __init__(self, code: str, message: str, stage: str = None, retryable: bool = False, **kwargs):
        details = kwargs.get("details", {})
        if stage:
            details["stage"] = stage
        details["retryable"] = retryable
        
        super().__init__(
            code=code,
            message=message,
            status_code=422,
            details=details,
            **kwargs
        )


class ServerError(APIError):
    """Внутренняя ошибка сервера"""
    def __init__(self, message: str = "Произошла внутренняя ошибка сервера", **kwargs):
        super().__init__(
            code="INTERNAL_SERVER_ERROR",
            message=message,
            status_code=500,
            details={"support_contact": "support@example.com"},
            **kwargs
        )
```

---

## 🎯 Обработчик ошибок в FastAPI

### Глобальный обработчик:

```python
# Псевдокод
from fastapi import Request, status
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError

@app.exception_handler(APIError)
async def api_error_handler(request: Request, exc: APIError):
    """Обработчик для API ошибок"""
    exc.request_id = request.state.request_id
    exc.path = str(request.url.path)
    
    return JSONResponse(
        status_code=exc.status_code,
        content=exc.to_dict()
    )


@app.exception_handler(RequestValidationError)
async def validation_error_handler(request: Request, exc: RequestValidationError):
    """Обработчик для ошибок валидации FastAPI"""
    errors = {}
    for error in exc.errors():
        field = ".".join(str(loc) for loc in error["loc"] if loc != "body")
        if field not in errors:
            errors[field] = []
        errors[field].append(error["msg"])
    
    api_error = ValidationError(
        message="Ошибка валидации данных",
        fields=errors,
        request_id=request.state.request_id,
        path=str(request.url.path)
    )
    
    return JSONResponse(
        status_code=422,
        content=api_error.to_dict()
    )


@app.exception_handler(Exception)
async def general_exception_handler(request: Request, exc: Exception):
    """Обработчик для неожиданных ошибок"""
    # Логируем ошибку
    logger.error(f"Unhandled exception: {exc}", exc_info=True)
    
    # Создаем общую ошибку сервера
    server_error = ServerError(
        request_id=request.state.request_id,
        path=str(request.url.path)
    )
    
    return JSONResponse(
        status_code=500,
        content=server_error.to_dict()
    )
```

---

## 📋 Полный список кодов ошибок

### Валидация (400, 422):
- `VALIDATION_ERROR`
- `INVALID_FILE_FORMAT`
- `FILE_TOO_LARGE`
- `MISSING_REQUIRED_FIELD`
- `INVALID_FIELD_VALUE`
- `INVALID_EMAIL`
- `INVALID_PASSWORD`

### Аутентификация (401):
- `UNAUTHORIZED`
- `INVALID_CREDENTIALS`
- `TOKEN_EXPIRED`
- `TOKEN_INVALID`
- `TOKEN_MISSING`
- `API_KEY_INVALID`
- `API_KEY_EXPIRED`

### Авторизация (403):
- `FORBIDDEN`
- `INSUFFICIENT_PERMISSIONS`
- `ROLE_REQUIRED`
- `BATCH_PROCESSING_FORBIDDEN`
- `RESOURCE_ACCESS_DENIED`
- `USER_BLOCKED`

### Не найдено (404):
- `NOT_FOUND`
- `DOCUMENT_NOT_FOUND`
- `USER_NOT_FOUND`
- `COMPANY_NOT_FOUND`
- `MODEL_NOT_FOUND`
- `TEMPLATE_NOT_FOUND`
- `EXPORT_NOT_FOUND`

### Конфликт (409):
- `CONFLICT`
- `DUPLICATE_EMAIL`
- `DUPLICATE_TELEGRAM_ID`
- `DOCUMENT_ALREADY_PROCESSING`
- `RESOURCE_EXISTS`

### Rate Limiting (429):
- `RATE_LIMIT_EXCEEDED`
- `DOCUMENT_UPLOAD_LIMIT_EXCEEDED`
- `API_CALL_LIMIT_EXCEEDED`

### Обработка (422, 500):
- `DOCUMENT_PROCESSING_FAILED`
- `OCR_FAILED`
- `ML_INFERENCE_FAILED`
- `FILE_CORRUPTED`
- `UNSUPPORTED_FILE_TYPE`
- `EXTRACTION_FAILED`
- `VISUAL_ANALYSIS_FAILED`

### Сервер (500, 502, 503):
- `INTERNAL_SERVER_ERROR`
- `DATABASE_ERROR`
- `EXTERNAL_SERVICE_ERROR`
- `SERVICE_UNAVAILABLE`
- `MODEL_LOADING_FAILED`

---

## 🔍 Обработка ошибок на клиенте

### TypeScript типы:

```typescript
interface APIError {
    error: {
        code: string;
        message: string;
        details?: Record<string, any>;
        type: string;
        timestamp: string;
        request_id: string;
        path: string;
    };
}

class APIErrorHandler {
    static handle(error: APIError): void {
        const errorCode = error.error.code;
        
        switch (errorCode) {
            case 'TOKEN_EXPIRED':
                // Обновить токен
                this.refreshToken();
                break;
            
            case 'RATE_LIMIT_EXCEEDED':
                // Показать сообщение с временем ожидания
                const retryAfter = error.error.details.retry_after_seconds;
                this.showRateLimitMessage(retryAfter);
                break;
            
            case 'BATCH_PROCESSING_FORBIDDEN':
                // Показать сообщение о необходимости VIP
                this.showVIPRequiredMessage();
                break;
            
            case 'VALIDATION_ERROR':
                // Показать ошибки валидации
                this.showValidationErrors(error.error.details.fields);
                break;
            
            default:
                // Общая обработка
                this.showErrorMessage(error.error.message);
        }
    }
}
```

---

## ✅ Резюме

### Формат ошибок:

1. ✅ **Единый формат JSON** - структурированный ответ об ошибке
2. ✅ **HTTP коды** - стандартные коды статусов
3. ✅ **Коды ошибок** - уникальные идентификаторы
4. ✅ **Детали** - дополнительная информация для отладки
5. ✅ **Трассировка** - request_id для отслеживания

### Категории:

1. ✅ **Валидация** - 400, 422
2. ✅ **Аутентификация** - 401
3. ✅ **Авторизация** - 403
4. ✅ **Не найдено** - 404
5. ✅ **Конфликт** - 409
6. ✅ **Rate Limiting** - 429
7. ✅ **Обработка** - 422, 500
8. ✅ **Сервер** - 500, 502, 503

---

**Формат ошибок API готов к реализации!**
