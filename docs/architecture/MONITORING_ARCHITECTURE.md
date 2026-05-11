# MONITORING_ARCHITECTURE.md - Архитектура мониторинга и логирования

**Дата:** 2025-12-14  
**Статус:** Концептуальное проектирование

---

## 🎯 Цель документа

Определить стратегию мониторинга и логирования для системы PDF Check Auth: структурированное логирование, метрики, алерты, трассировка и аудит.

---

## 📋 Общие принципы

### 1. Структурированное логирование
- Все логи в формате JSON для легкого парсинга
- Контекстная информация в каждом логе
- Correlation ID для трассировки запросов

### 2. Observability (Наблюдаемость)
- **Logs** - что произошло
- **Metrics** - сколько и как часто
- **Traces** - как запрос проходит через систему

### 3. Минимальное влияние на производительность
- Асинхронное логирование где возможно
- Буферизация логов
- Выборочное логирование в production

### 4. Безопасность
- Не логировать чувствительные данные (пароли, API ключи, персональные данные)
- Маскирование данных при необходимости

---

## 📝 Логирование (Logging)

### Технологии:

**structlog** - структурированное логирование для Python
- JSON формат по умолчанию
- Контекстные переменные
- Производительность
- Легкая интеграция с существующим кодом

### Уровни логирования:

1. **DEBUG** - детальная информация для разработки
2. **INFO** - информационные сообщения (обычные операции)
3. **WARNING** - предупреждения (не критичные проблемы)
4. **ERROR** - ошибки (требуют внимания)
5. **CRITICAL** - критические ошибки (система не может работать)

**Настройка уровней:**
- Development: DEBUG
- Production: INFO (или WARNING для снижения объема)

---

### Структура лога:

```json
{
    "timestamp": "2025-12-14T10:30:45.123Z",
    "level": "INFO",
    "logger": "api.document_upload",
    "message": "Document uploaded successfully",
    "correlation_id": "req_abc123def456",
    "user_id": 123,
    "company_id": 456,
    "document_id": 789,
    "file_size": 1024000,
    "processing_time_ms": 250,
    "ip_address": "192.168.1.1",
    "user_agent": "Mozilla/5.0...",
    "request_id": "req_abc123def456",
    "context": {
        "endpoint": "/api/v1/documents/upload",
        "method": "POST",
        "status_code": 200
    }
}
```

---

### Категории логов:

#### 1. **API запросы**

**Что логировать:**
- Все входящие запросы (метод, путь, параметры)
- Ответы (статус код, время выполнения)
- Ошибки (исключения, stack traces)

**Пример:**
```python
import structlog

logger = structlog.get_logger("api")

@router.post("/api/v1/documents/upload")
async def upload_document(...):
    request_id = generate_request_id()
    start_time = time.time()
    
    logger.info(
        "api_request_started",
        request_id=request_id,
        method="POST",
        path="/api/v1/documents/upload",
        user_id=user.id,
        ip_address=request.client.host
    )
    
    try:
        result = await process_document(...)
        processing_time = (time.time() - start_time) * 1000
        
        logger.info(
            "api_request_completed",
            request_id=request_id,
            status_code=200,
            processing_time_ms=processing_time,
            document_id=result.id
        )
        
        return result
    except Exception as e:
        processing_time = (time.time() - start_time) * 1000
        
        logger.error(
            "api_request_failed",
            request_id=request_id,
            status_code=500,
            processing_time_ms=processing_time,
            error=str(e),
            error_type=type(e).__name__,
            exc_info=True  # Включает stack trace
        )
        
        raise
```

---

#### 2. **Аутентификация и авторизация**

**Что логировать:**
- Успешные и неудачные попытки входа
- Создание/отзыв токенов и API ключей
- Изменение ролей пользователей
- Доступ к защищенным ресурсам

**Пример:**
```python
logger.info(
    "user_login_success",
    user_id=user.id,
    email=user.email,  # Можно замаскировать: mask_email(user.email)
    ip_address=request.client.host,
    user_agent=request.headers.get("user-agent"),
    timestamp=datetime.utcnow().isoformat()
)

logger.warning(
    "user_login_failed",
    email=email,  # Замаскированный
    ip_address=request.client.host,
    reason="invalid_password",
    attempt_count=attempts,
    timestamp=datetime.utcnow().isoformat()
)

logger.info(
    "role_changed",
    target_user_id=target_user.id,
    old_role="user",
    new_role="vip",
    changed_by=admin_user.id,
    timestamp=datetime.utcnow().isoformat()
)
```

---

#### 3. **Обработка документов**

**Что логировать:**
- Начало обработки документа
- Этапы обработки (парсинг, ML анализ, извлечение данных)
- Результаты анализа
- Ошибки обработки

**Пример:**
```python
logger.info(
    "document_processing_started",
    document_id=document.id,
    file_size=file.size,
    user_id=user.id,
    company_id=company.id
)

logger.info(
    "document_processing_stage",
    document_id=document.id,
    stage="metadata_analysis",
    stage_duration_ms=150
)

logger.info(
    "document_processing_completed",
    document_id=document.id,
    processing_time_ms=2500,
    authenticity_status="authentic",
    authenticity_confidence=0.95,
    extracted_fields_count=7
)
```

---

#### 4. **ML модели**

**Что логировать:**
- Загрузка моделей
- Использование моделей для анализа
- Предсказания моделей (с уверенностью)
- Ошибки инференса
- Переобучение моделей

**Пример:**
```python
logger.info(
    "model_loaded",
    model_version="v1.2.0",
    model_type="visual_anomaly_detector",
    model_size_mb=45.2,
    load_time_ms=1200
)

logger.info(
    "model_inference",
    document_id=document.id,
    model_version="v1.2.0",
    model_type="visual_anomaly_detector",
    inference_time_ms=350,
    prediction="suspicious",
    confidence=0.87,
    input_features_count=1024
)

logger.warning(
    "model_inference_slow",
    model_version="v1.2.0",
    inference_time_ms=5000,  # Превышает порог
    threshold_ms=3000
)
```

---

#### 5. **Системные события**

**Что логировать:**
- Запуск/остановка сервисов
- Изменение конфигурации
- Ошибки подключения к БД/Redis
- Превышение лимитов (rate limiting)
- Критические системные ошибки

**Пример:**
```python
logger.info(
    "service_started",
    service="api",
    version="1.0.0",
    environment="production",
    timestamp=datetime.utcnow().isoformat()
)

logger.error(
    "database_connection_failed",
    error=str(e),
    retry_count=3,
    next_retry_in_seconds=60
)

logger.warning(
    "rate_limit_exceeded",
    user_id=user.id,
    operation="document_upload",
    limit=20,
    retry_after_seconds=3600
)
```

---

### Correlation ID (Трассировка запросов)

**Назначение:** Отслеживание запроса через всю систему

**Реализация:**
```python
from contextvars import ContextVar
import uuid

correlation_id_var: ContextVar[str] = ContextVar('correlation_id', default=None)

def get_correlation_id() -> str:
    """Получить или создать correlation ID"""
    corr_id = correlation_id_var.get()
    if not corr_id:
        corr_id = f"req_{uuid.uuid4().hex[:12]}"
        correlation_id_var.set(corr_id)
    return corr_id

# Middleware для FastAPI
@app.middleware("http")
async def add_correlation_id(request: Request, call_next):
    # Получаем из заголовка или создаем новый
    corr_id = request.headers.get("X-Correlation-ID") or f"req_{uuid.uuid4().hex[:12]}"
    correlation_id_var.set(corr_id)
    
    response = await call_next(request)
    response.headers["X-Correlation-ID"] = corr_id
    return response
```

**Использование:**
- Все логи содержат `correlation_id`
- Передается в заголовках HTTP запросов
- Сохраняется в контексте асинхронных задач
- Позволяет отследить весь путь запроса

---

### Хранение логов:

#### 1. **Локальные файлы** (для разработки и небольших инсталляций)

**Структура:**
```
logs/
├── app.log              # Текущий лог
├── app.log.1            # Ротация
├── app.log.2
├── api.log              # Только API логи
├── ml.log               # Только ML логи
└── errors.log           # Только ошибки
```

**Ротация:**
- По размеру (100MB) или времени (день)
- Хранение последних N файлов (например, 7 дней)
- Сжатие старых логов

#### 2. **Централизованное хранилище** (для production)

**Варианты:**
- **ELK Stack** (Elasticsearch, Logstash, Kibana)
- **Loki + Grafana** (легковесная альтернатива)
- **Cloud решения** (AWS CloudWatch, Google Cloud Logging, Azure Monitor)

**Рекомендация:** Loki + Grafana (легко настроить, хорошо интегрируется с Prometheus)

---

## 📊 Метрики (Metrics)

### Технологии:

**Prometheus** - сбор и хранение метрик
- Pull модель (Prometheus опрашивает endpoints)
- Time-series база данных
- PromQL для запросов
- Интеграция с Grafana

**prometheus-client** - библиотека для Python

---

### Типы метрик:

#### 1. **Counter** (Счетчик)
- Монотонно возрастающее значение
- Примеры: количество запросов, ошибок, загруженных документов

#### 2. **Gauge** (Измеритель)
- Значение, которое может увеличиваться и уменьшаться
- Примеры: количество активных соединений, размер очереди, использование памяти

#### 3. **Histogram** (Гистограмма)
- Распределение значений в buckets
- Примеры: время выполнения запросов, размер файлов

#### 4. **Summary** (Сводка)
- Подобно Histogram, но с квантилями
- Примеры: время выполнения запросов (p50, p95, p99)

---

### Метрики для отслеживания:

#### API метрики:

```python
from prometheus_client import Counter, Histogram, Gauge

# Счетчики
api_requests_total = Counter(
    'api_requests_total',
    'Total number of API requests',
    ['method', 'endpoint', 'status_code']
)

api_errors_total = Counter(
    'api_errors_total',
    'Total number of API errors',
    ['method', 'endpoint', 'error_type']
)

# Гистограммы (время выполнения)
api_request_duration_seconds = Histogram(
    'api_request_duration_seconds',
    'API request duration in seconds',
    ['method', 'endpoint'],
    buckets=[0.1, 0.5, 1.0, 2.0, 5.0, 10.0]
)

# Измерители
api_active_requests = Gauge(
    'api_active_requests',
    'Number of active API requests',
    ['endpoint']
)
```

**Примеры метрик:**
- `api_requests_total{method="POST", endpoint="/api/v1/documents/upload", status_code="200"}`
- `api_request_duration_seconds{method="POST", endpoint="/api/v1/documents/upload", quantile="0.95"}`
- `api_errors_total{method="POST", endpoint="/api/v1/documents/upload", error_type="ValidationError"}`

---

#### Метрики обработки документов:

```python
documents_processed_total = Counter(
    'documents_processed_total',
    'Total number of processed documents',
    ['status', 'authenticity_status']
)

document_processing_duration_seconds = Histogram(
    'document_processing_duration_seconds',
    'Document processing duration',
    ['stage'],  # metadata, visual, extraction
    buckets=[0.5, 1.0, 2.0, 5.0, 10.0, 30.0]
)

documents_in_queue = Gauge(
    'documents_in_queue',
    'Number of documents waiting for processing'
)
```

---

#### Метрики ML моделей:

```python
model_inferences_total = Counter(
    'model_inferences_total',
    'Total number of model inferences',
    ['model_version', 'model_type']
)

model_inference_duration_seconds = Histogram(
    'model_inference_duration_seconds',
    'Model inference duration',
    ['model_version', 'model_type'],
    buckets=[0.1, 0.5, 1.0, 2.0, 5.0]
)

model_confidence = Histogram(
    'model_confidence',
    'Model prediction confidence',
    ['model_version', 'model_type'],
    buckets=[0.0, 0.5, 0.7, 0.8, 0.9, 0.95, 1.0]
)

model_accuracy = Gauge(
    'model_accuracy',
    'Model accuracy on validation set',
    ['model_version', 'model_type']
)
```

---

#### Системные метрики:

```python
# База данных
db_connections_active = Gauge(
    'db_connections_active',
    'Number of active database connections'
)

db_query_duration_seconds = Histogram(
    'db_query_duration_seconds',
    'Database query duration',
    ['query_type']
)

# Redis
redis_operations_total = Counter(
    'redis_operations_total',
    'Total Redis operations',
    ['operation', 'status']
)

redis_operations_duration_seconds = Histogram(
    'redis_operations_duration_seconds',
    'Redis operation duration',
    ['operation']
)

# Файловая система
storage_used_bytes = Gauge(
    'storage_used_bytes',
    'Storage used in bytes',
    ['type']  # documents, images, models
)

# Системные ресурсы
system_cpu_usage = Gauge(
    'system_cpu_usage',
    'CPU usage percentage'
)

system_memory_usage_bytes = Gauge(
    'system_memory_usage_bytes',
    'Memory usage in bytes'
)
```

---

#### Метрики безопасности:

```python
auth_failed_logins_total = Counter(
    'auth_failed_logins_total',
    'Total failed login attempts',
    ['email', 'ip_address']
)

auth_successful_logins_total = Counter(
    'auth_successful_logins_total',
    'Total successful logins',
    ['user_role']
)

rate_limit_exceeded_total = Counter(
    'rate_limit_exceeded_total',
    'Total rate limit violations',
    ['user_id', 'operation', 'limit']
)
```

---

### Endpoint для метрик:

**GET `/metrics`** - Prometheus endpoint

```python
from prometheus_client import generate_latest, CONTENT_TYPE_LATEST
from fastapi import Response

@router.get("/metrics")
async def metrics():
    return Response(
        content=generate_latest(),
        media_type=CONTENT_TYPE_LATEST
    )
```

---

## 📈 Визуализация (Grafana)

### Дашборды:

#### 1. **API Overview**
- Запросы в секунду (RPS)
- Время ответа (p50, p95, p99)
- Количество ошибок
- Топ endpoints по запросам
- Топ ошибок

#### 2. **Document Processing**
- Количество обработанных документов
- Время обработки по этапам
- Распределение статусов подлинности
- Очередь обработки
- Успешность обработки

#### 3. **ML Models**
- Использование моделей
- Время инференса
- Уверенность предсказаний
- Точность моделей
- Сравнение версий моделей

#### 4. **System Health**
- CPU, Memory, Disk usage
- Активные соединения с БД
- Redis операции
- Использование хранилища

#### 5. **Security**
- Попытки входа (успешные/неудачные)
- Превышения rate limits
- Изменения ролей
- Подозрительная активность

---

## 🚨 Алерты (Alerts)

### Типы алертов:

#### 1. **Критичные** (требуют немедленного внимания)

**Высокий уровень ошибок:**
```
rate(api_errors_total[5m]) > 10
```
- Более 10 ошибок в минуту

**Высокое время ответа:**
```
histogram_quantile(0.95, api_request_duration_seconds) > 5
```
- 95-й перцентиль времени ответа > 5 секунд

**Недоступность сервиса:**
```
up == 0
```
- Сервис не отвечает на запросы Prometheus

**Критическая ошибка БД:**
```
db_connections_active / db_connections_max > 0.9
```
- Использование соединений с БД > 90%

---

#### 2. **Важные** (требуют внимания в ближайшее время)

**Медленная обработка документов:**
```
histogram_quantile(0.95, document_processing_duration_seconds) > 30
```
- 95-й перцентиль времени обработки > 30 секунд

**Высокое использование памяти:**
```
system_memory_usage_bytes / system_memory_total_bytes > 0.85
```
- Использование памяти > 85%

**Много документов в очереди:**
```
documents_in_queue > 100
```
- Более 100 документов в очереди

**Низкая точность модели:**
```
model_accuracy < 0.9
```
- Точность модели < 90%

---

#### 3. **Информационные** (для мониторинга)

**Много неудачных попыток входа:**
```
rate(auth_failed_logins_total[15m]) > 5
```
- Более 5 неудачных попыток входа за 15 минут

**Превышение rate limits:**
```
rate(rate_limit_exceeded_total[1h]) > 10
```
- Более 10 превышений rate limit в час

---

### Каналы уведомлений:

1. **Email** - для критичных и важных алертов
2. **Slack/Telegram** - для оперативных уведомлений
3. **PagerDuty/Opsgenie** - для критичных алертов (on-call)
4. **Веб-интерфейс** - панель алертов в Grafana

---

## 🔍 Аудит (Audit Logging)

### События для аудита:

#### 1. **Управление пользователями**
- Создание пользователя
- Изменение роли пользователя
- Блокировка/разблокировка пользователя
- Удаление пользователя

#### 2. **Управление настройками**
- Изменение rate limiting настроек
- Изменение batch processing настроек
- Изменение политики паролей
- Изменение AI настроек
- Изменение системных лимитов

#### 3. **Доступ к данным**
- Просмотр документов других пользователей (админом)
- Экспорт данных
- Массовая загрузка документов

#### 4. **ML модели**
- Загрузка новой модели
- Активация модели в production
- Переобучение модели

---

### Структура audit лога:

```json
{
    "timestamp": "2025-12-14T10:30:45.123Z",
    "event_type": "role_changed",
    "actor": {
        "user_id": 1,
        "email": "admin@example.com",
        "role": "admin",
        "ip_address": "192.168.1.1"
    },
    "target": {
        "user_id": 123,
        "email": "user@example.com"
    },
    "changes": {
        "field": "role",
        "old_value": "user",
        "new_value": "vip"
    },
    "metadata": {
        "request_id": "req_abc123",
        "user_agent": "Mozilla/5.0..."
    }
}
```

---

### Хранение audit логов:

- **Отдельная таблица в БД** (`audit_logs`)
- **Отдельный файл** (`audit.log`)
- **Неизменяемое хранилище** (для compliance)

---

## 🎯 Резюме решений

### Логирование:
- ✅ **structlog** для структурированного логирования
- ✅ JSON формат для всех логов
- ✅ Correlation ID для трассировки
- ✅ Разные уровни логирования
- ✅ Категоризация логов (API, Auth, Documents, ML, System)
- ✅ Локальное хранение + централизованное (Loki/Grafana)

### Метрики:
- ✅ **Prometheus** для сбора метрик
- ✅ Метрики API, документов, ML, системы, безопасности
- ✅ Endpoint `/metrics` для Prometheus

### Визуализация:
- ✅ **Grafana** для дашбордов
- ✅ Дашборды: API, Documents, ML, System, Security

### Алерты:
- ✅ Критичные, важные, информационные
- ✅ Уведомления: Email, Slack, PagerDuty
- ✅ Настраиваемые пороги

### Аудит:
- ✅ Отдельные audit логи для важных событий
- ✅ Хранение в БД и файлах
- ✅ Неизменяемое хранилище для compliance

---

## 🤔 Спорные моменты и решения

### 1. Уровень детализации логов в production

**Вопрос:** Какой уровень логирования использовать в production?

**Решение:**
- **INFO** по умолчанию для production
- **DEBUG** только для конкретных компонентов при необходимости (через переменные окружения)
- **WARNING** для снижения объема логов в высоконагруженных системах
- Настраиваемо через веб-интерфейс для админов

**Пример конфигурации:**
```python
LOG_LEVELS = {
    "production": {
        "default": "INFO",
        "api": "INFO",
        "ml": "WARNING",  # ML логи могут быть очень частыми
        "database": "WARNING",
        "security": "INFO"  # Всегда логируем события безопасности
    },
    "development": {
        "default": "DEBUG"
    }
}
```

---

### 2. Хранение логов - срок и ротация

**Вопрос:** Сколько хранить логи и как часто делать ротацию?

**Решение:**
- **Локальные файлы:** 7 дней (настраиваемо)
- **Централизованное хранилище (Loki/ELK):** 30 дней (настраиваемo)
- **Audit логи:** 1 год (для compliance)
- **Метрики (Prometheus):** 15 дней (настраиваемо)
- **Сжатие:** старые логи (>7 дней) сжимаются автоматически

**Настройки через веб-интерфейс:**
- Срок хранения для каждого типа логов
- Размер файлов перед ротацией
- Количество файлов для хранения

---

### 3. Персональные данные в логах

**Вопрос:** Что можно логировать, а что нельзя?

**Решение:**
- ✅ **Можно:** user_id, company_id, document_id, IP адрес (последний октет замаскирован), email (замаскирован)
- ❌ **Нельзя:** пароли, полные API ключи (только префикс), полные номера карт, полные персональные данные

**Маскирование:**
```python
def mask_email(email: str) -> str:
    """user@example.com -> u***@example.com"""
    if "@" in email:
        local, domain = email.split("@", 1)
        if len(local) > 1:
            return f"{local[0]}***@{domain}"
        return f"***@{domain}"
    return "***"

def mask_ip(ip: str) -> str:
    """192.168.1.1 -> 192.168.1.***"""
    parts = ip.split(".")
    if len(parts) == 4:
        return f"{parts[0]}.{parts[1]}.{parts[2]}.***"
    return "***"

def mask_api_key(key: str) -> str:
    """pk_live_abc123def456 -> pk_live_abc***"""
    if len(key) > 8:
        return f"{key[:8]}***"
    return "***"
```

---

### 4. Производительность логирования

**Вопрос:** Синхронное или асинхронное логирование?

**Решение:**
- **Асинхронное логирование** для production (не блокирует обработку запросов)
- **Буферизация логов** перед записью (batch запись)
- **Отдельный процесс/поток** для записи логов
- **Fallback на синхронное** при ошибках асинхронной записи

**Реализация:**
```python
import asyncio
from queue import Queue
import threading

class AsyncLogHandler:
    def __init__(self, buffer_size=100, flush_interval=5):
        self.queue = Queue(maxsize=buffer_size)
        self.flush_interval = flush_interval
        self.worker_thread = threading.Thread(target=self._worker, daemon=True)
        self.worker_thread.start()
    
    def log(self, record):
        try:
            self.queue.put_nowait(record)
        except Queue.Full:
            # Fallback: синхронная запись при переполнении
            self._write_sync(record)
    
    def _worker(self):
        batch = []
        while True:
            try:
                record = self.queue.get(timeout=self.flush_interval)
                batch.append(record)
                
                if len(batch) >= self.flush_interval:
                    self._write_batch(batch)
                    batch = []
            except Queue.Empty:
                if batch:
                    self._write_batch(batch)
                    batch = []
```

---

### 5. Метрики для пользователей vs админов

**Вопрос:** Какие метрики показывать обычным пользователям, а какие только админам?

**Решение:**
- **Обычные пользователи:** только свои метрики (количество документов, статистика обработки)
- **VIP пользователи:** расширенная статистика по своим документам
- **Админы:** все метрики системы (API, система, все пользователи)

---

### 6. Реальное время vs агрегированные данные

**Вопрос:** Показывать данные в реальном времени или агрегированные?

**Решение:**
- **Веб-интерфейс:** агрегированные данные (обновление каждые 30 секунд - 1 минута)
- **API для мониторинга:** может предоставлять данные в реальном времени через WebSocket
- **Grafana:** данные в реальном времени (обновление каждые 5-15 секунд)

---

## 🖥️ Мониторинг в веб-интерфейсе

### Для обычных пользователей (role: user)

#### 1. **Личная статистика**

**Раздел "Моя статистика":**
- Количество загруженных документов (всего, за сегодня, за неделю, за месяц)
- Статус обработки документов (pending, processing, completed, failed)
- Распределение по статусам подлинности (authentic, suspicious, fake)
- График загрузок по дням/неделям
- Среднее время обработки документов

**API endpoint:**
```
GET /api/v1/users/me/stats
```

**Response:**
```json
{
    "total_documents": 150,
    "documents_today": 5,
    "documents_this_week": 25,
    "documents_this_month": 80,
    "by_status": {
        "completed": 140,
        "processing": 5,
        "failed": 5
    },
    "by_authenticity": {
        "authentic": 120,
        "suspicious": 15,
        "fake": 5
    },
    "average_processing_time_seconds": 2.5,
    "upload_timeline": [
        {"date": "2025-12-14", "count": 5},
        {"date": "2025-12-13", "count": 8}
    ]
}
```

#### 2. **История загрузок**

**Раздел "Мои документы":**
- Список загруженных документов
- Фильтры: по дате, статусу, подлинности
- Поиск по имени файла
- Статус обработки каждого документа
- Быстрый просмотр результатов

---

### Для VIP пользователей (role: vip)

**Все что у обычных пользователей +:**

#### 1. **Расширенная статистика**

- Детальная статистика по этапам обработки
- Время обработки по этапам (metadata, visual, extraction)
- Успешность извлечения полей
- Статистика по банкам
- Тренды и сравнения

**API endpoint:**
```
GET /api/v1/users/me/stats/detailed
```

**Response:**
```json
{
    "processing_stages": {
        "metadata_analysis": {
            "avg_duration_ms": 150,
            "success_rate": 0.98
        },
        "visual_analysis": {
            "avg_duration_ms": 1200,
            "success_rate": 0.95
        },
        "data_extraction": {
            "avg_duration_ms": 800,
            "success_rate": 0.92
        }
    },
    "field_extraction_stats": {
        "recipient": {"extracted": 0.95, "partial": 0.03, "missing": 0.02},
        "amount": {"extracted": 0.98, "partial": 0.01, "missing": 0.01},
        "date": {"extracted": 0.97, "partial": 0.02, "missing": 0.01}
    },
    "by_bank": {
        "Сбербанк": {"count": 50, "authentic": 48, "suspicious": 2},
        "ВТБ": {"count": 30, "authentic": 28, "suspicious": 2}
    }
}
```

#### 2. **Batch обработка статистика**

- История batch загрузок
- Прогресс текущих batch задач
- Статистика по batch обработке

---

### Для администраторов (role: admin)

**Все что у VIP +:**

#### 1. **Системный мониторинг**

**Раздел "Мониторинг системы":**

**Дашборд:**
- Общая статистика системы (RPS, время ответа, ошибки)
- Графики в реальном времени (обновление каждые 30 секунд)
- Топ endpoints по запросам
- Топ ошибок
- Распределение статусов документов по всей системе

**API endpoints:**
```
GET /api/v1/admin/metrics/overview
GET /api/v1/admin/metrics/api
GET /api/v1/admin/metrics/documents
GET /api/v1/admin/metrics/ml
GET /api/v1/admin/metrics/system
```

**Response (overview):**
```json
{
    "timestamp": "2025-12-14T10:30:00Z",
    "api": {
        "requests_per_second": 15.5,
        "avg_response_time_ms": 250,
        "p95_response_time_ms": 500,
        "p99_response_time_ms": 1200,
        "error_rate": 0.02,
        "total_requests": 15000,
        "total_errors": 300
    },
    "documents": {
        "processed_today": 500,
        "in_queue": 25,
        "processing": 10,
        "avg_processing_time_seconds": 2.5,
        "success_rate": 0.95
    },
    "system": {
        "cpu_usage_percent": 45.2,
        "memory_usage_percent": 62.5,
        "disk_usage_percent": 35.8,
        "active_db_connections": 15,
        "max_db_connections": 50
    }
}
```

#### 2. **Метрики API**

- Запросы в секунду по endpoints
- Время ответа (p50, p95, p99)
- Количество ошибок по типам
- Rate limiting статистика
- Топ пользователей по запросам

#### 3. **Метрики обработки документов**

- Количество обработанных документов
- Время обработки по этапам
- Распределение по статусам подлинности
- Очередь обработки
- Успешность обработки
- Топ компаний по количеству документов

#### 4. **Метрики ML моделей**

- Использование моделей (количество инференсов)
- Время инференса по моделям
- Уверенность предсказаний
- Точность моделей (если доступна)
- Сравнение версий моделей
- Рекомендации по переобучению

#### 5. **Системные метрики**

- CPU, Memory, Disk usage
- Активные соединения с БД
- Redis операции и использование памяти
- Использование файлового хранилища
- Сетевые метрики

#### 6. **Метрики безопасности**

- Попытки входа (успешные/неудачные)
- Превышения rate limits
- Изменения ролей
- Подозрительная активность (множественные неудачные попытки)
- Активные сессии

#### 7. **Логи системы**

**Раздел "Логи системы":**
- Просмотр логов в реальном времени (WebSocket)
- Фильтры: уровень, компонент, временной диапазон
- Поиск по логам
- Экспорт логов
- Correlation ID для трассировки запросов

**API endpoints:**
```
GET /api/v1/admin/logs
GET /api/v1/admin/logs/{log_id}
GET /api/v1/admin/logs/search
WS /api/v1/admin/logs/stream  # WebSocket для real-time логов
```

**Response (logs list):**
```json
{
    "logs": [
        {
            "id": "log_123",
            "timestamp": "2025-12-14T10:30:45.123Z",
            "level": "ERROR",
            "logger": "api.document_upload",
            "message": "Failed to process document",
            "correlation_id": "req_abc123",
            "user_id": 123,
            "document_id": 789,
            "error": "File too large",
            "stack_trace": "..."
        }
    ],
    "total": 1000,
    "page": 1,
    "per_page": 50
}
```

#### 8. **Алерты**

**Раздел "Алерты":**
- Активные алерты
- История алертов
- Настройка порогов алертов
- Уведомления о новых алертах

**API endpoints:**
```
GET /api/v1/admin/alerts
GET /api/v1/admin/alerts/{alert_id}
PUT /api/v1/admin/alerts/{alert_id}/acknowledge
GET /api/v1/admin/alerts/settings
PUT /api/v1/admin/alerts/settings
```

#### 9. **Аудит**

**Раздел "Аудит":**
- История изменений настроек
- История изменений ролей пользователей
- История доступа к данным
- Фильтры по типу события, пользователю, дате
- Экспорт audit логов

**API endpoints:**
```
GET /api/v1/admin/audit
GET /api/v1/admin/audit/{event_id}
GET /api/v1/admin/audit/export
```

---

### Компоненты веб-интерфейса для мониторинга

#### 1. **Дашборды**

- Интерактивные графики (Chart.js, D3.js, или Plotly)
- Обновление данных в реальном времени (WebSocket или polling)
- Настраиваемые виджеты
- Сохранение настроек дашборда

#### 2. **Таблицы с метриками**

- Сортировка и фильтрация
- Пагинация
- Экспорт в CSV/JSON
- Быстрые фильтры

#### 3. **Логи viewer**

- Цветовая подсветка по уровням
- Поиск и фильтры
- Автопрокрутка для real-time логов
- Копирование correlation ID
- Переход к связанным логам по correlation ID

#### 4. **Алерты панель**

- Цветовая индикация (критичные, важные, информационные)
- Фильтры по статусу, типу, времени
- Acknowledge алертов
- Настройка уведомлений

---

### Настройки мониторинга через веб-интерфейс (только для админов)

**Раздел "Настройки мониторинга":**

1. **Уровни логирования**
   - Настройка уровня логирования для каждого компонента
   - Включение/выключение DEBUG логов

2. **Хранение логов**
   - Срок хранения для каждого типа логов
   - Настройки ротации файлов
   - Настройки централизованного хранилища

3. **Метрики**
   - Интервал сбора метрик
   - Срок хранения метрик
   - Включение/выключение конкретных метрик

4. **Алерты**
   - Пороги для алертов
   - Каналы уведомлений
   - Включение/выключение алертов

**API endpoints:**
```
GET /api/v1/admin/monitoring/settings
PUT /api/v1/admin/monitoring/settings
```

---

## ✅ Резюме решений по спорным моментам

### Логирование:
- ✅ Уровень логирования: INFO для production, настраиваемо через веб
- ✅ Хранение: 7 дней локально, 30 дней централизованно, 1 год для audit
- ✅ Персональные данные: маскирование email, IP, API ключей
- ✅ Производительность: асинхронное логирование с буферизацией

### Метрики:
- ✅ Разделение по ролям: пользователи видят только свои метрики, админы - все
- ✅ Реальное время: агрегированные данные в веб-интерфейсе (30 сек - 1 мин), real-time через WebSocket

### Веб-интерфейс:
- ✅ **Обычные пользователи:** личная статистика, история загрузок
- ✅ **VIP:** расширенная статистика, batch обработка
- ✅ **Админы:** полный мониторинг системы, логи, алерты, аудит, настройки

---

**Следующий шаг:** Frontend/UI (пункт 1).

