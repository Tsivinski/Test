# CACHING_STRATEGY.md - Стратегия кэширования

**Дата:** 2025-12-14  
**Статус:** Детальное проектирование

---

## 🎯 Цель документа

Определить полную стратегию кэширования для системы PDF Check Auth: что кэшировать, где кэшировать (Redis vs память), TTL для каждого типа данных, стратегию инвалидации кэша.

---

## 🏗️ Архитектура кэширования

### Принцип: Двухуровневое кэширование

**Уровень 1: Redis** - распределенный кэш для данных, которые могут быть использованы несколькими процессами  
**Уровень 2: Память приложения** - быстрый кэш для часто используемых данных в рамках одного процесса

---

## 📊 Что кэшировать в Redis

### 1. Результаты анализа документов

**Ключ:** `document:result:{document_id}`  
**TTL:** 7 дней (результаты анализа редко меняются после завершения)  
**Формат:** JSON

**Пример:**
```json
{
    "document_id": "doc_12345",
    "authenticity_status": "suspicious",
    "authenticity_score": 0.65,
    "extracted_data": {...},
    "cached_at": "2025-01-15T10:00:00Z"
}
```

**Инвалидация:**
- При обновлении документа (новая разметка, исправление)
- При переобработке документа
- Ручная инвалидация через API

---

### 2. Статистика пользователей

**Ключ:** `user:stats:{user_id}`  
**TTL:** 5 минут (статистика обновляется при загрузке новых документов)  
**Формат:** JSON

**Пример:**
```json
{
    "user_id": 1,
    "total_documents": 150,
    "documents_today": 5,
    "by_status": {...},
    "by_authenticity": {...},
    "cached_at": "2025-01-15T10:00:00Z"
}
```

**Инвалидация:**
- При загрузке нового документа пользователем
- При изменении статуса документа
- Автоматически через TTL (5 минут)

---

### 3. Статистика компаний

**Ключ:** `company:stats:{company_id}`  
**TTL:** 10 минут  
**Формат:** JSON

**Инвалидация:**
- При загрузке документа любым пользователем компании
- Автоматически через TTL

---

### 4. Списки документов (с фильтрами)

**Ключ:** `documents:list:{user_id}:{filters_hash}`  
**TTL:** 2 минуты  
**Формат:** JSON (массив document_id)

**Пример:**
```json
{
    "document_ids": ["doc_12345", "doc_12346", ...],
    "total_count": 150,
    "page": 1,
    "per_page": 20,
    "cached_at": "2025-01-15T10:00:00Z"
}
```

**Инвалидация:**
- При загрузке нового документа
- При изменении статуса документа
- Автоматически через TTL

---

### 5. Активные ML модели

**Ключ:** `model:active:{model_name}`  
**TTL:** Бессрочно (до изменения модели)  
**Формат:** JSON (метаданные модели)

**Пример:**
```json
{
    "model_name": "vision_ai",
    "version": "v1.1.0",
    "model_path": "storage/models/vision_ai/v1.1.0/",
    "is_active": true,
    "cached_at": "2025-01-15T10:00:00Z"
}
```

**Инвалидация:**
- При активации новой версии модели
- При деактивации модели

---

### 6. Банковские шаблоны

**Ключ:** `bank:template:{bank_name}`  
**TTL:** Бессрочно (до изменения шаблона)  
**Формат:** JSON (template_data)

**Инвалидация:**
- При обновлении шаблона банка
- При создании нового шаблона

---

### 7. Настройки системы

**Ключ:** `settings:{category}` (например, `settings:ai`, `settings:rate_limiting`)  
**TTL:** Бессрочно (до изменения настроек)  
**Формат:** JSON

**Пример:**
```json
{
    "category": "ai",
    "settings": {
        "min_examples_for_retrain": 10,
        "auto_retrain_enabled": true
    },
    "cached_at": "2025-01-15T10:00:00Z"
}
```

**Инвалидация:**
- При изменении настроек через веб-интерфейс
- При обновлении через API

---

### 8. Rate Limit счетчики

**Ключ:** `rate_limit:{user_id}:{operation}:{window_start}`  
**TTL:** Равно window_seconds (динамический)  
**Формат:** Integer (количество запросов)

**Пример:**
```json
{
    "count": 15,
    "limit": 20,
    "window_start": "2025-01-15T10:00:00Z",
    "expires_at": "2025-01-15T11:00:00Z"
}
```

**Инвалидация:**
- Автоматически через TTL (окно времени)

---

### 9. Сессии пользователей (опционально)

**Ключ:** `session:{session_id}`  
**TTL:** 24 часа (или время жизни сессии)  
**Формат:** JSON

**Инвалидация:**
- При выходе пользователя
- При истечении TTL
- При принудительном завершении сессии

---

### 10. OCR результаты (для дедупликации)

**Ключ:** `ocr:result:{file_hash}`  
**TTL:** 30 дней  
**Формат:** JSON (результаты OCR)

**Инвалидация:**
- Автоматически через TTL (30 дней)
- Ручная очистка при необходимости

---

## 💾 Что кэшировать в памяти приложения

### 1. Настройки системы (горячий кэш)

**Ключ:** `settings_cache` (словарь в памяти)  
**TTL:** До перезапуска приложения или изменения настроек  
**Обновление:** При старте приложения + при изменении настроек

**Преимущества:**
- Мгновенный доступ (нет сетевого запроса)
- Используется для каждого запроса

---

### 2. Активные модели (метаданные)

**Ключ:** `models_cache` (словарь в памяти)  
**TTL:** До перезапуска приложения или активации новой модели

**Преимущества:**
- Быстрый доступ к метаданным моделей
- Используется при каждом анализе документа

---

### 3. Банковские шаблоны (горячий кэш)

**Ключ:** `bank_templates_cache` (словарь в памяти)  
**TTL:** До перезапуска приложения или изменения шаблона

**Преимущества:**
- Быстрый template matching
- Используется при каждом анализе документа

---

### 4. Конфигурация приложения

**Ключ:** `app_config` (объект в памяти)  
**TTL:** До перезапуска приложения

**Содержит:**
- Пути к директориям
- Лимиты файлов
- Настройки подключения к БД

---

## ⏱️ TTL для разных типов данных

### Таблица TTL:

| Тип данных | Redis TTL | Память TTL | Причина |
|------------|-----------|------------|---------|
| Результаты анализа | 7 дней | - | Редко меняются после завершения |
| Статистика пользователя | 5 минут | - | Обновляется при загрузке документов |
| Статистика компании | 10 минут | - | Обновляется реже |
| Списки документов | 2 минуты | - | Часто меняются |
| Активные модели | Бессрочно | До перезапуска | Меняются редко |
| Банковские шаблоны | Бессрочно | До перезапуска | Меняются редко |
| Настройки системы | Бессрочно | До перезапуска | Меняются редко |
| Rate limit счетчики | window_seconds | - | Динамический |
| Сессии | 24 часа | - | Время жизни сессии |
| OCR результаты | 30 дней | - | Для дедупликации |

---

## 🔄 Стратегия инвалидации кэша

### 1. Автоматическая инвалидация по TTL

**Принцип:** Данные автоматически удаляются из кэша при истечении TTL

**Использование:**
- Статистика (5-10 минут)
- Списки документов (2 минуты)
- Rate limit счетчики (окно времени)

---

### 2. Инвалидация при изменении данных

**Триггеры:**

**При загрузке документа:**
```python
# Псевдокод
def upload_document(file, user_id):
    # Сохраняем документ
    document = save_document(file, user_id)
    
    # Инвалидируем кэш
    invalidate_cache([
        f"user:stats:{user_id}",
        f"company:stats:{document.company_id}",
        f"documents:list:{user_id}:*"  # Все списки пользователя
    ])
    
    return document
```

**При обновлении документа:**
```python
# Псевдокод
def update_document(document_id, updates):
    # Обновляем документ
    document = update_document_in_db(document_id, updates)
    
    # Инвалидируем кэш результата
    invalidate_cache([
        f"document:result:{document_id}",
        f"user:stats:{document.user_id}",
        f"documents:list:{document.user_id}:*"
    ])
    
    return document
```

**При изменении настроек:**
```python
# Псевдокод
def update_settings(category, settings):
    # Обновляем настройки
    save_settings(category, settings)
    
    # Инвалидируем кэш
    invalidate_cache([
        f"settings:{category}",
        "settings_cache"  # Кэш в памяти
    ])
    
    # Обновляем кэш в памяти
    update_memory_cache(f"settings:{category}", settings)
```

**При активации новой модели:**
```python
# Псевдокод
def activate_model(model_name, version):
    # Активируем модель
    activate_model_in_db(model_name, version)
    
    # Инвалидируем кэш
    invalidate_cache([
        f"model:active:{model_name}",
        "models_cache"  # Кэш в памяти
    ])
    
    # Обновляем кэш в памяти
    update_memory_cache(f"model:{model_name}", get_model_metadata(model_name, version))
```

---

### 3. Паттерны инвалидации

**Wildcard инвалидация:**

```python
# Псевдокод
def invalidate_user_documents_cache(user_id):
    """
    Инвалидирует все кэши документов пользователя
    """
    # Используем Redis SCAN для поиска ключей
    pattern = f"documents:list:{user_id}:*"
    keys = redis_client.scan_iter(match=pattern)
    
    for key in keys:
        redis_client.delete(key)
```

**Групповая инвалидация:**

```python
# Псевдокод
def invalidate_document_related_cache(document_id, user_id, company_id):
    """
    Инвалидирует все кэши, связанные с документом
    """
    keys = [
        f"document:result:{document_id}",
        f"user:stats:{user_id}",
        f"company:stats:{company_id}",
        f"documents:list:{user_id}:*",
        f"documents:list:{company_id}:*"
    ]
    
    invalidate_cache(keys)
```

---

## 🔧 Реализация кэширования

### Класс CacheManager:

```python
# Псевдокод
class CacheManager:
    def __init__(self, redis_client, memory_cache):
        self.redis = redis_client
        self.memory = memory_cache
    
    def get(self, key, use_memory=True):
        """
        Получает значение из кэша
        """
        # Сначала проверяем память
        if use_memory and key in self.memory:
            return self.memory[key]
        
        # Затем Redis
        value = self.redis.get(key)
        if value:
            # Десериализуем JSON
            data = json.loads(value)
            
            # Сохраняем в память для следующего раза
            if use_memory:
                self.memory[key] = data
            
            return data
        
        return None
    
    def set(self, key, value, ttl=None, use_memory=True):
        """
        Сохраняет значение в кэш
        """
        # Сохраняем в Redis
        serialized = json.dumps(value)
        if ttl:
            self.redis.setex(key, ttl, serialized)
        else:
            self.redis.set(key, serialized)
        
        # Сохраняем в память
        if use_memory:
            self.memory[key] = value
    
    def invalidate(self, keys):
        """
        Инвалидирует ключи в кэше
        """
        # Удаляем из Redis
        for key in keys:
            if '*' in key:
                # Wildcard паттерн
                pattern_keys = list(self.redis.scan_iter(match=key))
                if pattern_keys:
                    self.redis.delete(*pattern_keys)
            else:
                self.redis.delete(key)
            
            # Удаляем из памяти
            if key in self.memory:
                del self.memory[key]
    
    def get_or_set(self, key, func, ttl=None, use_memory=True):
        """
        Получает из кэша или вычисляет и сохраняет
        """
        value = self.get(key, use_memory)
        if value is None:
            value = func()
            self.set(key, value, ttl, use_memory)
        return value
```

---

## 📊 Метрики кэширования

### Отслеживаемые метрики:

1. **Hit Rate** - процент попаданий в кэш
2. **Miss Rate** - процент промахов кэша
3. **Average Response Time** - среднее время ответа с кэшем и без
4. **Cache Size** - размер кэша в Redis
5. **Eviction Rate** - частота вытеснения данных

### API для мониторинга:

```
GET /api/v1/admin/cache/stats
GET /api/v1/admin/cache/keys
DELETE /api/v1/admin/cache/invalidate/{key_pattern}
```

---

## 🔒 Безопасность кэша

### Правила:

1. **Не кэшировать чувствительные данные:**
   - Пароли
   - API ключи
   - Токены доступа

2. **Валидация данных:**
   - Проверка целостности данных из кэша
   - Проверка TTL перед использованием

3. **Изоляция данных:**
   - Разные базы данных Redis для разных окружений
   - Префиксы ключей для разных приложений

---

## ✅ Резюме

### Стратегия кэширования:

1. ✅ **Redis** - для распределенного кэша (результаты анализа, статистика, списки)
2. ✅ **Память приложения** - для горячего кэша (настройки, модели, шаблоны)
3. ✅ **TTL** - определены для каждого типа данных
4. ✅ **Инвалидация** - автоматическая по TTL и при изменении данных
5. ✅ **Метрики** - отслеживание эффективности кэширования

### Ключевые решения:

- ✅ Результаты анализа кэшируются на 7 дней (редко меняются)
- ✅ Статистика кэшируется на 5-10 минут (часто обновляется)
- ✅ Настройки и модели кэшируются бессрочно (меняются редко)
- ✅ Двухуровневое кэширование для максимальной производительности

---

**Стратегия кэширования готова к реализации!**
