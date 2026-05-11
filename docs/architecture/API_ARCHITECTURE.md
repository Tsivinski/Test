# API_ARCHITECTURE.md - Архитектура API и взаимодействие компонентов

**Дата:** 2025-12-14  
**Статус:** Концептуальное проектирование

---

## 🎯 Цель документа

Продумать архитектуру API и взаимодействие между компонентами системы для эффективной обработки чеков.

---

## 🏗️ Общая архитектура взаимодействия

### Принципы:

1. **Асинхронная обработка** - долгие операции выполняются асинхронно
2. **Разделение ответственности** - каждый компонент отвечает за свою задачу
3. **Слабая связанность** - компоненты общаются через четко определенные интерфейсы
4. **Масштабируемость** - возможность горизонтального масштабирования
5. **Надежность** - обработка ошибок и fallback механизмы

---

## 📡 API Layer (FastAPI)

### Структура API

**Базовый URL:** `/api/v1`

**Группы endpoints:**

1. **Documents** - работа с документами
2. **Checks** - управление чеками и результатами анализа
3. **ML** - управление моделями и обучением
4. **Settings** - настройки ИИ системы
5. **Analytics** - аналитика и статистика
6. **Users/Companies** - управление пользователями и компаниями

---

## 🔄 Поток обработки документа

### Рекомендуемый подход: Гибридный

**Быстрая обработка (<1 сек) → синхронно**  
**Долгая обработка (>1 сек) → асинхронно**

**Логика выбора:**
```python
async def process_document(document):
    # Оцениваем сложность документа
    estimated_time = estimate_processing_time(document)
    
    if estimated_time < 1.0:  # Быстрая обработка
        return await process_synchronously(document)
    else:  # Долгая обработка
        task_id = await create_async_task(document)
        return {"task_id": task_id, "status": "processing"}
```

---

## 📋 API Endpoints

### 1. Documents API

#### POST `/api/v1/documents/upload`
**Загрузка документа для анализа**

**Request:**
```json
{
    "file": "<multipart/form-data>",
    "company_id": 123,
    "user_id": 456,
    "options": {
        "async": true,
        "priority": "normal"  // normal/high/low
    }
}
```

**Response (синхронная обработка):**
```json
{
    "document_id": "doc_12345",
    "status": "completed",
    "result": {
        "metadata_analysis": {...},
        "visual_analysis": {...},
        "extracted_data": {...},
        "authenticity": {...}
    },
    "processing_time_ms": 850
}
```

**Response (асинхронная обработка):**
```json
{
    "document_id": "doc_12345",
    "task_id": "task_67890",
    "status": "processing",
    "estimated_time_seconds": 3,
    "websocket_url": "ws://api/v1/ws/tasks/task_67890",
    "check_status_url": "/api/v1/documents/doc_12345/status"
}
```

---

#### GET `/api/v1/documents/{document_id}/status`
**Проверить статус обработки (для асинхронных задач)**

**Response:**
```json
{
    "document_id": "doc_12345",
    "status": "processing",  // queued/processing/completed/failed
    "progress": 0.65,  // 0.0-1.0
    "current_step": "visual_analysis",
    "steps": {
        "metadata_extraction": {"status": "completed", "time_ms": 50},
        "ocr": {"status": "completed", "time_ms": 200},
        "visual_analysis": {"status": "processing", "progress": 0.65},
        "data_extraction": {"status": "pending"},
        "authenticity_check": {"status": "pending"}
    },
    "estimated_time_remaining_seconds": 2,
    "result": null  // или результат если completed
}
```

---

#### GET `/api/v1/documents/{document_id}/result`
**Получить результат анализа**

**Response:** (см. формат в AI_SYSTEM_DESIGN.md)

---

### 2. Checks API

#### GET `/api/v1/checks`
**Список чеков с фильтрацией и пагинацией**

**Query Parameters:**
- `company_id` - фильтр по компании
- `user_id` - фильтр по пользователю
- `status` - фильтр по статусу подлинности (original/suspicious/fake)
- `date_from` - фильтр по дате (от)
- `date_to` - фильтр по дате (до)
- `page` - номер страницы
- `page_size` - размер страницы

**Response:**
```json
{
    "items": [
        {
            "check_id": "check_123",
            "document_id": "doc_12345",
            "authenticity_status": "suspicious",
            "authenticity_score": 0.65,
            "extracted_data": {
                "amount": 1234.56,
                "date_time": "2024-01-15T14:30:25"
            },
            "created_at": "2024-01-15T14:30:25Z"
        }
    ],
    "total": 150,
    "page": 1,
    "page_size": 20,
    "pages": 8
}
```

---

#### POST `/api/v1/checks/{check_id}/label`
**Разметить чек для обучения**

**Request:**
```json
{
    "label": "original",  // original/fake
    "corrected_data": {  // Опционально - исправленные данные
        "amount": 1234.56,
        "recipient": {
            "name": "Исправленное название"
        }
    },
    "feedback": "Комментарий эксперта"
}
```

---

### 3. ML API

#### GET `/api/v1/ml/models`
**Список доступных моделей**

#### GET `/api/v1/ml/training/status`
**Статус обучения моделей**

#### POST `/api/v1/ml/training/start`
**Запустить обучение модели вручную**

---

### 4. Settings API

#### GET `/api/v1/ai/settings`
**Получить все настройки ИИ**

#### PUT `/api/v1/ai/settings/{category}`
**Обновить настройки категории**

#### GET `/api/v1/settings/rate-limiting`
**Получить настройки rate limiting**

#### PUT `/api/v1/settings/rate-limiting`
**Обновить настройки rate limiting**

#### GET `/api/v1/settings/batch-processing`
**Получить настройки batch processing**

#### PUT `/api/v1/settings/batch-processing`
**Обновить настройки batch processing**

---

### 5. Analytics API

#### GET `/api/v1/analytics/overview`
**Общая статистика**

---

## 🔄 Приоритеты задач

**Что это значит:** Когда пользователь загружает документ, он может указать приоритет обработки. Это влияет на порядок обработки в очереди.

### Уровни приоритетов:

1. **high** - Высокий приоритет
   - Обрабатываются первыми
   - Используется для срочных задач
   - Примеры: VIP клиенты, критичные документы

2. **normal** - Обычный приоритет (по умолчанию)
   - Стандартная обработка
   - Большинство документов

3. **low** - Низкий приоритет
   - Обрабатываются в последнюю очередь
   - Используется для фоновых задач
   - Примеры: массовая загрузка, не срочные документы

### Реализация:

**Очереди Celery с приоритетами:**
```python
# Конфигурация очередей
celery_app.conf.update(
    task_routes={
        'tasks.process_document': {
            'queue': 'documents',
            'priority': 5  # По умолчанию normal
        }
    },
    task_default_priority=5,
)

# При создании задачи
@app.post("/api/v1/documents/upload")
async def upload_document(file: UploadFile, priority: str = "normal"):
    priority_map = {
        "high": 9,
        "normal": 5,
        "low": 1
    }
    
    task = process_document_async.apply_async(
        args=[document_id],
        priority=priority_map.get(priority, 5)
    )
```

**Логика обработки:**
- Задачи с высоким приоритетом обрабатываются первыми
- Внутри одного приоритета - FIFO (первый пришел - первый обработан)
- Workers обрабатывают задачи по приоритету

**Ограничения:**
- Максимальное количество high priority задач в очереди (например, 100)
- Если очередь high priority переполнена → задачи падают в normal
- Rate limiting для high priority (чтобы не злоупотребляли)

---

## 🔄 WebSocket для real-time обновлений

**Цель:** Уведомлять клиента о прогрессе обработки в реальном времени

### Использование:

1. **Прогресс обработки документа** - обновления в реальном времени
2. **Статус обучения модели** - прогресс обучения
3. **Уведомления** - о завершении задач, ошибках

### Реализация:

**WebSocket endpoint:**
```python
from fastapi import WebSocket, WebSocketDisconnect

@app.websocket("/ws/tasks/{task_id}")
async def websocket_task_updates(websocket: WebSocket, task_id: str):
    await websocket.accept()
    
    try:
        # Подписываемся на обновления задачи
        async for update in get_task_updates_stream(task_id):
            await websocket.send_json({
                "type": "progress_update",
                "status": update.status,
                "progress": update.progress,
                "current_step": update.current_step,
                "message": update.message,
                "timestamp": update.timestamp.isoformat()
            })
            
            # Отправляем результат когда готов
            if update.status == "completed":
                await websocket.send_json({
                    "type": "result",
                    "data": update.result
                })
                break
            
            # Отправляем ошибку если произошла
            if update.status == "failed":
                await websocket.send_json({
                    "type": "error",
                    "error": update.error
                })
                break
                
    except WebSocketDisconnect:
        # Клиент отключился
        pass
    finally:
        await websocket.close()
```

**Стриминг обновлений из Celery:**
```python
# В Celery task
@celery_app.task(bind=True)
def process_document_async(self, document_id: str):
    # Обновляем прогресс через Redis pub/sub
    redis_client.publish(
        f"task_updates:{self.request.id}",
        json.dumps({
            "status": "processing",
            "progress": 0.1,
            "step": "metadata_extraction"
        })
    )
    
    # Обработка...
    
    redis_client.publish(
        f"task_updates:{self.request.id}",
        json.dumps({
            "status": "completed",
            "progress": 1.0,
            "result": result
        })
    )
```

**Клиентская сторона (JavaScript):**
```javascript
const ws = new WebSocket('ws://api/v1/ws/tasks/task_123');

ws.onmessage = (event) => {
    const update = JSON.parse(event.data);
    
    switch(update.type) {
        case 'progress_update':
            updateProgressBar(update.progress);
            updateStatus(update.status);
            updateCurrentStep(update.current_step);
            break;
            
        case 'result':
            displayResult(update.data);
            ws.close();
            break;
            
        case 'error':
            displayError(update.error);
            ws.close();
            break;
    }
};

ws.onerror = (error) => {
    console.error('WebSocket error:', error);
    // Fallback на polling
    startPolling();
};
```

**Fallback на polling:**
Если WebSocket недоступен → автоматический переход на HTTP polling:
```javascript
// Если WebSocket не работает
async function startPolling(taskId) {
    const interval = setInterval(async () => {
        const response = await fetch(`/api/v1/documents/${documentId}/status`);
        const status = await response.json();
        
        updateProgress(status.progress);
        
        if (status.status === 'completed' || status.status === 'failed') {
            clearInterval(interval);
        }
    }, 1000);  // Проверка каждую секунду
}
```

---

## 💾 Стратегия кэширования

**Цель:** Ускорить ответы API и снизить нагрузку на БД

### Что кэшировать:

#### 1. Результаты анализа документов
**Ключ:** `check_result:{check_id}`  
**TTL:** 24 часа  
**Почему:** Результаты анализа не меняются после обработки

```python
async def get_check_result(check_id: str):
    cache_key = f"check_result:{check_id}"
    
    # Проверяем кэш
    cached = await redis_client.get(cache_key)
    if cached:
        return json.loads(cached)
    
    # Получаем из БД
    result = await db.get_check_result(check_id)
    
    # Сохраняем в кэш
    await redis_client.setex(
        cache_key,
        86400,  # 24 часа
        json.dumps(result)
    )
    
    return result
```

#### 2. Настройки ИИ
**Ключ:** `ai_settings`  
**TTL:** 1 час (или до изменения)  
**Почему:** Настройки меняются редко, но часто запрашиваются

```python
async def get_ai_settings():
    cache_key = "ai_settings"
    
    cached = await redis_client.get(cache_key)
    if cached:
        return json.loads(cached)
    
    settings = await db.get_ai_settings()
    
    await redis_client.setex(cache_key, 3600, json.dumps(settings))
    return settings

# При изменении настроек - инвалидируем кэш
async def update_ai_settings(category: str, values: dict):
    await db.update_ai_settings(category, values)
    await redis_client.delete("ai_settings")  # Инвалидация
```

#### 3. Списки моделей
**Ключ:** `ml_models_list`  
**TTL:** 5 минут  
**Почему:** Модели меняются редко (при обучении)

```python
async def get_models_list():
    cache_key = "ml_models_list"
    
    cached = await redis_client.get(cache_key)
    if cached:
        return json.loads(cached)
    
    models = await db.get_models_list()
    
    await redis_client.setex(cache_key, 300, json.dumps(models))
    return models
```

#### 4. Статистика и аналитика
**Ключ:** `analytics:{type}:{period}`  
**TTL:** Зависит от периода
- Сегодня: 1 минута
- Неделя: 5 минут
- Месяц: 15 минут
- Год: 1 час

**Почему:** Статистика вычисляется долго, но не требует real-time точности

```python
async def get_analytics(period: str):
    cache_key = f"analytics:overview:{period}"
    
    ttl_map = {
        "today": 60,
        "week": 300,
        "month": 900,
        "year": 3600
    }
    
    cached = await redis_client.get(cache_key)
    if cached:
        return json.loads(cached)
    
    analytics = await compute_analytics(period)
    
    await redis_client.setex(
        cache_key,
        ttl_map.get(period, 300),
        json.dumps(analytics)
    )
    
    return analytics
```

#### 5. Списки чеков (с фильтрами)
**Ключ:** `checks_list:{hash_of_filters}`  
**TTL:** 30 секунд  
**Почему:** Часто запрашиваются, но данные могут меняться

```python
async def get_checks_list(filters: dict, page: int, page_size: int):
    # Создаем ключ из фильтров
    filter_hash = hashlib.md5(
        json.dumps(filters, sort_keys=True).encode()
    ).hexdigest()
    
    cache_key = f"checks_list:{filter_hash}:page_{page}:size_{page_size}"
    
    cached = await redis_client.get(cache_key)
    if cached:
        return json.loads(cached)
    
    checks = await db.get_checks_list(filters, page, page_size)
    
    await redis_client.setex(cache_key, 30, json.dumps(checks))
    return checks
```

#### 6. Пользовательские сессии
**Ключ:** `user_session:{user_id}`  
**TTL:** 30 минут  
**Почему:** Часто проверяется при каждом запросе

```python
async def get_user_session(user_id: int):
    cache_key = f"user_session:{user_id}"
    
    cached = await redis_client.get(cache_key)
    if cached:
        return json.loads(cached)
    
    session = await db.get_user_session(user_id)
    
    await redis_client.setex(cache_key, 1800, json.dumps(session))
    return session
```

### Стратегия инвалидации кэша:

**Автоматическая инвалидация:**
- При создании нового чека → инвалидируем списки чеков
- При изменении настроек → инвалидируем настройки
- При обучении модели → инвалидируем список моделей
- При разметке чека → инвалидируем статистику

**Ручная инвалидация:**
- API endpoint для очистки кэша: `POST /api/v1/cache/clear`
- Можно очистить весь кэш или по паттерну

### Многоуровневое кэширование:

1. **L1 Cache (In-memory)** - для очень частых запросов
   - Настройки ИИ
   - Текущий пользователь
   - TTL: 5 минут

2. **L2 Cache (Redis)** - для всех остальных данных
   - Результаты анализа
   - Списки
   - Статистика
   - TTL: зависит от типа данных

---

## 🚦 Rate Limiting

**Цель:** Защита от злоупотреблений и обеспечение справедливого использования ресурсов

### Стратегия rate limiting:

#### 1. По пользователю (User-based)

**Лимиты:**
- **Обычные пользователи:**
  - Загрузка документов: 20 запросов/час
  - API запросы: 200 запросов/час
  - WebSocket соединения: 5 одновременных

- **VIP пользователи:**
  - Загрузка документов: 100 запросов/час
  - API запросы: 1000 запросов/час
  - WebSocket соединения: 20 одновременных

- **Администраторы:**
  - Загрузка документов: 500 запросов/час
  - API запросы: 5000 запросов/час
  - WebSocket соединения: 50 одновременных

**Реализация:**
```python
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded

limiter = Limiter(
    key_func=lambda: get_current_user_id(),
    default_limits=["1000/hour"]
)

@app.post("/api/v1/documents/upload")
@limiter.limit("20/hour")  # 20 загрузок в час для обычных пользователей
async def upload_document(request: Request, file: UploadFile):
    # Проверка прав пользователя и применение соответствующего лимита
    user_role = get_user_role(request.user_id)
    if user_role == "vip":
        limiter.limit("100/hour")
    elif user_role == "admin":
        limiter.limit("500/hour")
    # ...
```

#### 2. По компании (Company-based)

**Лимиты:**
- Загрузка документов: 1000 запросов/час на компанию
- Общее количество чеков: зависит от тарифа

**Реализация:**
```python
@app.post("/api/v1/documents/upload")
@limiter.limit("100/hour", key_func=lambda: get_company_id())
async def upload_document(request: Request, file: UploadFile):
    # ...
```

#### 3. По IP адресу (IP-based)

**Лимиты:**
- Общие API запросы: 5000 запросов/час
- Защита от DDoS

**Реализация:**
```python
@app.post("/api/v1/documents/upload")
@limiter.limit("5000/hour", key_func=get_remote_address)
async def upload_document(request: Request, file: UploadFile):
    # ...
```

#### 4. По типу операции

**Разные лимиты для разных операций:**
- Загрузка документов: строже (100/час)
- Получение результатов: мягче (1000/час)
- Настройки: очень строго (10/час)
- Обучение моделей: очень строго (1/час)

### Реализация через Redis:

```python
import redis
from datetime import datetime, timedelta

redis_client = redis.Redis(host='localhost', port=6379, db=1)

async def check_rate_limit(user_id: int, operation: str, limit: int, window: int):
    """
    Проверка rate limit
    
    Args:
        user_id: ID пользователя
        operation: Тип операции (upload, api_call, etc.)
        limit: Максимальное количество запросов
        window: Окно времени в секундах
    """
    key = f"rate_limit:{user_id}:{operation}"
    
    # Получаем текущее количество запросов
    current = redis_client.get(key)
    
    if current is None:
        # Первый запрос в окне
        redis_client.setex(key, window, "1")
        return True
    
    current_count = int(current)
    
    if current_count >= limit:
        # Лимит превышен
        ttl = redis_client.ttl(key)
        return False, ttl  # Возвращаем время до сброса
    
    # Увеличиваем счетчик
    redis_client.incr(key)
    return True

# Использование с настройками из БД
@app.post("/api/v1/documents/upload")
async def upload_document(request: Request, file: UploadFile):
    user_id = get_current_user_id()
    user_role = get_user_role(user_id)
    
    # Получаем настройки rate limiting из БД/кэша
    rate_limits = await get_rate_limiting_settings()
    
    # Определяем лимит в зависимости от роли пользователя
    role_limits = {
        "user": rate_limits.user_limits,
        "vip": rate_limits.vip_limits,
        "admin": rate_limits.admin_limits
    }
    
    limits = role_limits.get(user_role, rate_limits.user_limits)
    upload_limit = limits.document_upload.limit
    upload_window = limits.document_upload.window
    
    allowed, ttl = await check_rate_limit(
        user_id=user_id,
        operation="document_upload",
        limit=upload_limit,
        window=upload_window
    )
    
    if not allowed:
        raise HTTPException(
            status_code=429,
            detail={
                "error": "RATE_LIMIT_EXCEEDED",
                "message": f"Превышен лимит загрузок ({upload_limit} в час). Попробуйте через {ttl} секунд",
                "limit": upload_limit,
                "window": upload_window,
                "retry_after": ttl
            }
        )
    
    # Обработка документа
    ...
```

### Ответ при превышении лимита:

```json
{
    "error": {
        "code": "RATE_LIMIT_EXCEEDED",
        "message": "Превышен лимит запросов",
        "details": {
            "limit": 20,  // Для обычных пользователей
            "window": "1 hour",
            "retry_after": 1234  // секунд до сброса
        }
    }
}
```

### Настройки rate limiting через веб-интерфейс:

**API для управления rate limiting:**

#### GET `/api/v1/settings/rate-limiting`
**Получить текущие настройки rate limiting**

**Response:**
```json
{
    "rate_limiting": {
        "enabled": true,
        "user_limits": {
            "document_upload": {"limit": 20, "window": 3600},
            "api_calls": {"limit": 200, "window": 3600},
            "websocket_connections": {"limit": 5}
        },
        "vip_limits": {
            "document_upload": {"limit": 100, "window": 3600},
            "api_calls": {"limit": 1000, "window": 3600},
            "websocket_connections": {"limit": 20}
        },
        "admin_limits": {
            "document_upload": {"limit": 500, "window": 3600},
            "api_calls": {"limit": 5000, "window": 3600},
            "websocket_connections": {"limit": 50}
        },
        "bypass_list": []  // Список пользователей без лимитов
    }
}
```

#### PUT `/api/v1/settings/rate-limiting`
**Обновить настройки rate limiting**

**Request:**
```json
{
    "enabled": true,
    "user_limits": {
        "document_upload": {"limit": 20, "window": 3600},
        "api_calls": {"limit": 200, "window": 3600}
    },
    "vip_limits": {
        "document_upload": {"limit": 100, "window": 3600},
        "api_calls": {"limit": 1000, "window": 3600}
    },
    "admin_limits": {
        "document_upload": {"limit": 500, "window": 3600},
        "api_calls": {"limit": 5000, "window": 3600}
    }
}
```

**Веб-интерфейс:**
- Раздел "Настройки" → "Rate Limiting"
- Формы для редактирования лимитов по ролям
- Валидация значений (min/max)
- Предпросмотр изменений
- История изменений

---

## 📦 Batch Processing (Массовая обработка)

**Вопрос:** Нужна ли массовая обработка документов?

**Мое мнение:** Да, нужна, но с ограничениями.

### Сценарии использования:

1. **Массовая загрузка чеков** - пользователь загружает много чеков сразу
2. **Импорт из файла** - загрузка списка файлов
3. **Повторная обработка** - переобработка старых чеков с новой моделью
4. **Экспорт и обработка** - обработка экспортированных данных

### Реализация:

#### POST `/api/v1/documents/batch/upload`
**Массовая загрузка документов (только для VIP и админов)**

**Требования:**
- Только пользователи с ролью `vip` или `admin`
- Обычные пользователи получают ошибку 403 Forbidden

**Request:**
```json
{
    "files": ["<multipart/form-data>", ...],  // До 50 файлов
    "company_id": 123,
    "options": {
        "priority": "low",  // Batch всегда low priority
        "notify_on_completion": true
    }
}
```

**Response:**
```json
{
    "batch_id": "batch_12345",
    "total_files": 50,
    "accepted_files": 48,
    "rejected_files": 2,
    "rejection_reasons": [
        {
            "filename": "file1.pdf",
            "reason": "File too large"
        }
    ],
    "estimated_time_seconds": 240,
    "websocket_url": "ws://api/v1/ws/batches/batch_12345"
}
```

#### GET `/api/v1/documents/batch/{batch_id}/status`
**Статус массовой обработки**

**Response:**
```json
{
    "batch_id": "batch_12345",
    "status": "processing",  // queued/processing/completed/failed
    "progress": 0.65,
    "total_files": 50,
    "processed_files": 32,
    "failed_files": 1,
    "completed_files": 31,
    "current_file": "file_33.pdf",
    "estimated_time_remaining_seconds": 120,
    "results": [
        {
            "document_id": "doc_1",
            "status": "completed",
            "result": {...}
        },
        {
            "document_id": "doc_2",
            "status": "failed",
            "error": "..."
        }
    ]
}
```

### Ограничения batch processing:

1. **Доступ:** Только для VIP пользователей и администраторов
   - Обычные пользователи получают информативное сообщение о необходимости VIP статуса
2. **Максимальное количество файлов:** 50 за один batch (настраиваемо)
3. **Максимальный размер batch:** 500MB (суммарно, настраиваемо)
4. **Приоритет:** Всегда low priority (не блокирует обычные запросы)
5. **Rate limiting:** 
   - VIP: 5 batch запросов в час (настраиваемо)
   - Admin: 20 batch запросов в час (настраиваемо)

### Настройки batch processing через веб-интерфейс:

**API для управления batch processing:**

#### GET `/api/v1/settings/batch-processing`
**Получить текущие настройки batch processing**

**Response:**
```json
{
    "batch_processing": {
        "enabled": true,
        "allowed_roles": ["vip", "admin"],
        "max_files_per_batch": 50,
        "max_batch_size_mb": 500,
        "rate_limits": {
            "vip": {
                "requests_per_hour": 5
            },
            "admin": {
                "requests_per_hour": 20
            }
        },
        "default_priority": "low",
        "user_message": {
            "title": "Массовая загрузка недоступна",
            "message": "Массовая загрузка документов доступна только для VIP пользователей",
            "upgrade_info": "Для доступа к массовой загрузке необходимо получить VIP статус",
            "contact": "support@example.com"
        }
    }
}
```

#### PUT `/api/v1/settings/batch-processing`
**Обновить настройки batch processing**

**Request:**
```json
{
    "enabled": true,
    "allowed_roles": ["vip", "admin"],
    "max_files_per_batch": 50,
    "max_batch_size_mb": 500,
    "rate_limits": {
        "vip": {
            "requests_per_hour": 5
        },
        "admin": {
            "requests_per_hour": 20
        }
    },
    "user_message": {
        "title": "Массовая загрузка недоступна",
        "message": "Массовая загрузка документов доступна только для VIP пользователей",
        "upgrade_info": "Для доступа к массовой загрузке необходимо получить VIP статус"
    }
}
```

**Веб-интерфейс:**
- Раздел "Настройки" → "Batch Processing"
- Настройка лимитов для VIP и админов
- Настройка максимального количества файлов и размера
- Редактирование сообщения для обычных пользователей
- Включение/выключение функции

### Хранение настроек

**Все настройки хранятся в БД:**
- Таблица `system_settings` для общих настроек
- Таблица `rate_limiting_settings` для rate limiting
- Таблица `batch_processing_settings` для batch processing
- Кэширование в Redis для быстрого доступа
- Автоматическая инвалидация кэша при изменении настроек

**Пример структуры БД:**
```sql
CREATE TABLE rate_limiting_settings (
    id SERIAL PRIMARY KEY,
    role VARCHAR(20) NOT NULL,  -- user, vip, admin
    operation VARCHAR(50) NOT NULL,  -- document_upload, api_calls, etc.
    limit_value INTEGER NOT NULL,
    window_seconds INTEGER NOT NULL,
    updated_at TIMESTAMP DEFAULT NOW(),
    updated_by INTEGER REFERENCES users(id)
);

CREATE TABLE batch_processing_settings (
    id SERIAL PRIMARY KEY,
    enabled BOOLEAN DEFAULT true,
    allowed_roles JSONB NOT NULL,  -- ["vip", "admin"]
    max_files_per_batch INTEGER DEFAULT 50,
    max_batch_size_mb INTEGER DEFAULT 500,
    rate_limits JSONB NOT NULL,  -- {"vip": {"requests_per_hour": 5}, ...}
    user_message JSONB NOT NULL,  -- Сообщение для обычных пользователей
    updated_at TIMESTAMP DEFAULT NOW(),
    updated_by INTEGER REFERENCES users(id)
);
```

**Использование настроек в коде:**
```python
# Получение настроек с кэшированием
async def get_rate_limiting_settings():
    cache_key = "rate_limiting_settings"
    
    cached = await redis_client.get(cache_key)
    if cached:
        return RateLimitingSettings(**json.loads(cached))
    
    # Получаем из БД
    settings = await db.get_rate_limiting_settings()
    
    # Сохраняем в кэш (TTL 1 час)
    await redis_client.setex(
        cache_key,
        3600,
        json.dumps(settings.dict())
    )
    
    return settings

# При изменении настроек - инвалидация кэша
async def update_rate_limiting_settings(new_settings: dict):
    await db.update_rate_limiting_settings(new_settings)
    await redis_client.delete("rate_limiting_settings")  # Инвалидация
    
    # Уведомляем всех workers об изменении настроек (опционально)
    await redis_client.publish("settings_updated", "rate_limiting")
```

### Важные моменты:

1. **Динамическое применение настроек** - изменения применяются сразу без перезапуска
2. **Кэширование** - настройки кэшируются для производительности
3. **Инвалидация кэша** - автоматическая при изменении через API
4. **Валидация** - проверка значений перед сохранением (min/max)
5. **История изменений** - логирование всех изменений настроек
6. **Права доступа** - только администраторы могут изменять настройки

### Реализация:

```python
@app.post("/api/v1/documents/batch/upload")
async def upload_batch(request: Request, files: List[UploadFile]):
    user_id = get_current_user_id()
    user_role = get_user_role(user_id)
    
    # Получаем настройки batch processing из БД/кэша
    batch_settings = await get_batch_processing_settings()
    
    # Проверка прав доступа
    if user_role not in batch_settings.allowed_roles:
        # Используем сообщение из настроек
        user_message = batch_settings.user_message
        raise HTTPException(
            status_code=403,
            detail={
                "error": "BATCH_PROCESSING_NOT_AVAILABLE",
                "title": user_message.title,
                "message": user_message.message,
                "user_role": user_role,
                "required_roles": batch_settings.allowed_roles,
                "upgrade_info": {
                    "message": user_message.upgrade_info,
                    "contact": user_message.contact
                }
            }
        )
    
    # Проверка rate limit для batch из настроек
    batch_rate_limits = batch_settings.rate_limits
    batch_limit = (
        batch_rate_limits.vip.requests_per_hour if user_role == "vip"
        else batch_rate_limits.admin.requests_per_hour
    )
    
    allowed, ttl = await check_rate_limit(
        user_id=user_id,
        operation="batch_upload",
        limit=batch_limit,
        window=3600
    )
    
    if not allowed:
        raise HTTPException(
            status_code=429,
            detail={
                "error": "RATE_LIMIT_EXCEEDED",
                "message": f"Превышен лимит batch запросов ({batch_limit} в час). Попробуйте через {ttl} секунд",
                "limit": batch_limit,
                "retry_after": ttl
            }
        )
    
    # Проверяем лимиты из настроек
    if len(files) > batch_settings.max_files_per_batch:
        raise HTTPException(
            status_code=400,
            detail={
                "error": "TOO_MANY_FILES",
                "message": f"Максимальное количество файлов: {batch_settings.max_files_per_batch}",
                "provided": len(files),
                "max_allowed": batch_settings.max_files_per_batch
            }
        )
    
    total_size = sum(f.size for f in files)
    max_size_bytes = batch_settings.max_batch_size_mb * 1024 * 1024
    if total_size > max_size_bytes:
        raise HTTPException(
            status_code=400,
            detail={
                "error": "BATCH_TOO_LARGE",
                "message": f"Максимальный размер batch: {batch_settings.max_batch_size_mb}MB",
                "provided_mb": round(total_size / 1024 / 1024, 2),
                "max_allowed_mb": batch_settings.max_batch_size_mb
            }
        )
    
    # Создание batch задачи
    batch_id = create_batch_task(files)
    return {"batch_id": batch_id, ...}

@celery_app.task(queue='low_priority')
def process_batch_async(batch_id: str, file_paths: list):
    results = []
    
    for i, file_path in enumerate(file_paths):
        try:
            # Обновляем прогресс
            update_batch_progress(
                batch_id,
                current=i+1,
                total=len(file_paths)
            )
            
            # Обрабатываем файл
            result = process_document(file_path)
            results.append({
                "document_id": result.document_id,
                "status": "completed",
                "result": result
            })
            
        except Exception as e:
            results.append({
                "document_id": None,
                "status": "failed",
                "error": str(e)
            })
    
    # Сохраняем результаты batch
    save_batch_results(batch_id, results)
    
    return results
```

### WebSocket для batch processing:

```python
@app.websocket("/ws/batches/{batch_id}")
async def websocket_batch_updates(websocket: WebSocket, batch_id: str):
    await websocket.accept()
    
    async for update in get_batch_updates_stream(batch_id):
        await websocket.send_json({
            "type": "batch_progress",
            "progress": update.progress,
            "processed": update.processed,
            "total": update.total,
            "current_file": update.current_file
        })
        
        if update.status == "completed":
            await websocket.send_json({
                "type": "batch_completed",
                "results": update.results
            })
            break
```

### Альтернатива: Streaming upload

**Для очень больших batch:**
- Загрузка файлов по одному через WebSocket
- Обработка в реальном времени
- Прогресс по каждому файлу

---

## 📊 Резюме решений

### 1. Приоритеты задач
- ✅ Три уровня: high/normal/low
- ✅ High priority обрабатываются первыми
- ✅ Ограничения на количество high priority задач
- ✅ Настраиваемо через веб-интерфейс

### 2. Real-time обновления
- ✅ WebSocket для прогресса обработки
- ✅ Fallback на HTTP polling
- ✅ Обновления для batch processing

### 3. Кэширование
- ✅ Многоуровневое (L1 in-memory, L2 Redis)
- ✅ Разные TTL для разных типов данных
- ✅ Автоматическая инвалидация при изменениях
- ✅ Ручная очистка кэша через API

### 4. Rate Limiting
- ✅ По пользователю, компании, IP
- ✅ Разные лимиты для разных операций
- ✅ **Обычные пользователи: 20 загрузок/час, 200 API запросов/час**
- ✅ **VIP пользователи: 100 загрузок/час, 1000 API запросов/час**
- ✅ **Администраторы: 500 загрузок/час, 5000 API запросов/час**
- ✅ **Полностью настраиваемо через веб-интерфейс**
- ✅ API endpoints для управления настройками
- ✅ История изменений настроек

### 5. Batch Processing
- ✅ **Только для VIP пользователей и администраторов**
- ✅ **Информативное сообщение для обычных пользователей** (не просто 403)
- ✅ Массовая загрузка до 50 файлов (настраиваемо)
- ✅ Всегда low priority
- ✅ Real-time прогресс через WebSocket
- ✅ Ограничения на размер и количество (настраиваемо)
- ✅ **VIP: 5 batch запросов/час, Admin: 20 batch запросов/час (настраиваемо)**
- ✅ **Полностью настраиваемо через веб-интерфейс**
- ✅ API endpoints для управления настройками
- ✅ Настройка сообщения для обычных пользователей

---

**Архитектура обновлена с учетом всех решений. Что думаешь? Нужны ли еще изменения?**

