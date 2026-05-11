# ML_MODELS_STORAGE.md - Архитектура хранения ML моделей

**Дата:** 2025-12-14  
**Статус:** Детальное проектирование

---

## 🎯 Цель документа

Определить полную архитектуру хранения ML моделей: структуру файлов, схему БД, версионирование, процесс обучения и развертывания, A/B тестирование.

---

## 📊 Типы моделей в системе

### 1. Vision AI Model
**Назначение:** Обнаружение визуальных аномалий на чеках  
**Архитектура:** EfficientNet-B4 или Vision Transformer (ViT)  
**Вход:** Изображение чека  
**Выход:** Heatmap аномалий, оценка подлинности

### 2. Extraction Model
**Назначение:** Извлечение структурированных данных из чека  
**Архитектура:** LayoutLM или ruBERT + NER  
**Вход:** Изображение + OCR текст  
**Выход:** Структурированные данные (получатель, отправитель, сумма, дата и т.д.)

### 3. Authenticity Model
**Назначение:** Оценка подлинности чека на основе метаданных и визуального анализа  
**Архитектура:** Ensemble (комбинация Vision AI + Metadata Analysis)  
**Вход:** Метаданные PDF + результаты визуального анализа  
**Выход:** Финальная оценка подлинности (authentic/suspicious/fake)

### 4. Ensemble Model
**Назначение:** Комбинирование результатов разных моделей  
**Архитектура:** Weighted ensemble  
**Вход:** Результаты всех моделей  
**Выход:** Финальный результат с весами моделей

---

## 📁 Структура хранения файлов

### Базовая структура:

```
storage/models/
├── vision_ai/
│   ├── v1.0.0/
│   │   ├── model.pt                    # PyTorch модель
│   │   ├── model.onnx                  # ONNX модель (опционально, для production)
│   │   ├── metadata.json               # Метаданные модели
│   │   ├── config.yaml                 # Конфигурация обучения
│   │   ├── metrics.json                # Метрики качества
│   │   └── training_log.txt            # Лог обучения
│   ├── v1.1.0/
│   │   └── ...
│   └── current -> v1.1.0/              # Симлинк на активную версию
├── extraction/
│   ├── v1.0.0/
│   │   ├── model.pt
│   │   ├── tokenizer.json              # Токенизатор для NLP
│   │   ├── metadata.json
│   │   └── config.yaml
│   └── current -> v1.0.0/
├── authenticity/
│   ├── v1.0.0/
│   │   ├── model.pt
│   │   ├── metadata.json
│   │   └── config.yaml
│   └── current -> v1.0.0/
└── ensemble/
    ├── v1.0.0/
    │   ├── config.json                  # Конфигурация ансамбля
    │   ├── weights.json                 # Веса моделей
    │   └── metadata.json
    └── current -> v1.0.0/
```

### Именование:

**Формат версии:** `v{major}.{minor}.{patch}/`

**Примеры:**
- `v1.0.0/` - первая версия (major release)
- `v1.1.0/` - минорное обновление (новые фичи)
- `v1.1.1/` - патч (исправления багов)
- `v2.0.0/` - мажорное обновление (breaking changes)

---

## 🗄️ Схема базы данных

### Таблица `model_versions`

**Согласованная схема:**

```sql
CREATE TABLE model_versions (
    id SERIAL PRIMARY KEY,
    
    -- Идентификация модели
    model_name VARCHAR(100) NOT NULL,  -- vision_ai, extraction, authenticity, ensemble
    version VARCHAR(50) NOT NULL,  -- v1.2.0 (semantic versioning)
    model_type VARCHAR(50) NOT NULL,  -- pytorch, onnx, torchscript
    
    -- Файлы модели
    model_path TEXT NOT NULL,  -- storage/models/{model_name}/{version}/
    model_size_bytes BIGINT,  -- Размер файла модели в байтах
    model_hash VARCHAR(64),  -- SHA-256 хеш файла модели
    
    -- Метаданные модели (детальные)
    metadata JSONB NOT NULL DEFAULT '{
        "architecture": {},
        "training_config": {},
        "hyperparameters": {},
        "dataset_info": {},
        "training_time": null,
        "training_samples": 0,
        "dependencies": {}
    }'::jsonb,
    
    -- Метрики качества
    accuracy NUMERIC(5, 4),
    precision NUMERIC(5, 4),
    recall NUMERIC(5, 4),
    f1_score NUMERIC(5, 4),
    validation_accuracy NUMERIC(5, 4),
    test_accuracy NUMERIC(5, 4),
    
    -- Дополнительные метрики (в JSONB)
    performance_metrics JSONB DEFAULT '{}'::jsonb,
    
    -- Статус модели
    status VARCHAR(20) NOT NULL DEFAULT 'training' CHECK (
        status IN ('training', 'testing', 'active', 'deprecated', 'archived')
    ),
    is_production BOOLEAN DEFAULT false,  -- Используется ли в production
    is_active BOOLEAN DEFAULT false,  -- Активна ли версия (для симлинка current)
    
    -- A/B тестирование
    ab_test_enabled BOOLEAN DEFAULT false,
    ab_test_started_at TIMESTAMP,
    ab_test_ends_at TIMESTAMP,
    ab_test_traffic_percentage INTEGER CHECK (
        ab_test_traffic_percentage >= 0 AND ab_test_traffic_percentage <= 100
    ),
    
    -- Данные обучения
    training_data_hash VARCHAR(64),  -- Хеш данных обучения (для воспроизводимости)
    training_data_size INTEGER,  -- Количество примеров в обучающей выборке
    
    -- Связи
    trained_by INTEGER REFERENCES users(id),
    parent_version_id INTEGER REFERENCES model_versions(id),  -- Версия на основе которой обучена
    
    -- Метаданные
    created_at TIMESTAMP NOT NULL DEFAULT NOW(),
    activated_at TIMESTAMP,  -- Когда активирована в production
    deprecated_at TIMESTAMP,
    updated_at TIMESTAMP NOT NULL DEFAULT NOW(),
    
    -- Ограничения
    CONSTRAINT model_versions_name_version_unique UNIQUE (model_name, version)
);

-- Индексы
CREATE INDEX idx_model_versions_model_name ON model_versions(model_name);
CREATE INDEX idx_model_versions_version ON model_versions(version);
CREATE INDEX idx_model_versions_status ON model_versions(status);
CREATE INDEX idx_model_versions_is_production ON model_versions(is_production) 
    WHERE is_production = true;
CREATE INDEX idx_model_versions_is_active ON model_versions(is_active) 
    WHERE is_active = true;
CREATE INDEX idx_model_versions_created_at ON model_versions(created_at);

-- Композитные индексы
CREATE INDEX idx_model_versions_name_version ON model_versions(model_name, version);
CREATE INDEX idx_model_versions_name_status ON model_versions(model_name, status);
CREATE INDEX idx_model_versions_name_active ON model_versions(model_name, is_active) 
    WHERE is_active = true;

-- GIN индекс для metadata и performance_metrics
CREATE INDEX idx_model_versions_metadata_gin ON model_versions USING GIN(metadata);
CREATE INDEX idx_model_versions_performance_metrics_gin ON model_versions USING GIN(performance_metrics);

-- Триггер для updated_at
CREATE TRIGGER update_model_versions_updated_at BEFORE UPDATE ON model_versions
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
```

### Маппинг model_name ↔ директория:

| model_name (БД) | Директория (файловая система) |
|-----------------|------------------------------|
| `vision_ai` | `storage/models/vision_ai/` |
| `extraction` | `storage/models/extraction/` |
| `authenticity` | `storage/models/authenticity/` |
| `ensemble` | `storage/models/ensemble/` |

---

## 📝 Формат метаданных модели

### Файл `metadata.json`:

```json
{
    "model_name": "vision_ai",
    "version": "v1.0.0",
    "model_type": "pytorch",
    "architecture": {
        "type": "EfficientNet-B4",
        "input_size": [224, 224],
        "num_classes": 2,
        "pretrained": true,
        "pretrained_source": "ImageNet"
    },
    "training": {
        "date": "2025-01-15T10:00:00Z",
        "duration_hours": 12.5,
        "samples": {
            "train": 10000,
            "validation": 2000,
            "test": 1000
        },
        "config": {
            "batch_size": 32,
            "learning_rate": 0.001,
            "epochs": 50,
            "optimizer": "AdamW",
            "loss_function": "CrossEntropyLoss",
            "scheduler": "CosineAnnealingLR"
        },
        "hyperparameters": {
            "weight_decay": 0.0001,
            "dropout": 0.3,
            "augmentation": {
                "rotation": 15,
                "brightness": 0.2,
                "contrast": 0.2
            }
        }
    },
    "dataset": {
        "hash": "a1b2c3d4e5f6...",
        "description": "Чеки от разных банков",
        "banks": ["Сбербанк", "ВТБ", "Альфа-Банк"],
        "date_range": {
            "from": "2024-01-01",
            "to": "2024-12-31"
        }
    },
    "performance": {
        "accuracy": 0.95,
        "precision": 0.94,
        "recall": 0.92,
        "f1_score": 0.93,
        "validation_accuracy": 0.94,
        "test_accuracy": 0.93,
        "confusion_matrix": [[950, 50], [30, 970]],
        "roc_auc": 0.98
    },
    "dependencies": {
        "pytorch": "2.0.0",
        "torchvision": "0.15.0",
        "onnx": "1.14.0",
        "onnxruntime": "1.15.0"
    },
    "deployment": {
        "onnx_available": true,
        "onnx_path": "model.onnx",
        "onnx_size_bytes": 45678901,
        "inference_time_ms": 45.2
    }
}
```

---

## 🔄 Процесс обучения и развертывания

### 1. Обучение новой модели

**Шаги:**

1. **Подготовка данных:**
   ```python
   # Получаем данные для обучения из training_data
   training_samples = db.query(training_data).filter(
       training_data.is_verified == true,
       training_data.used_in_training == false
   ).limit(10000).all()
   ```

2. **Обучение:**
   ```python
   # Обучаем модель
   model = train_model(training_samples, config)
   
   # Сохраняем модель
   version = "v1.1.0"
   model_dir = f"storage/models/vision_ai/{version}/"
   os.makedirs(model_dir, exist_ok=True)
     
   torch.save(model.state_dict(), f"{model_dir}model.pt")
   ```

3. **Оценка качества:**
   ```python
   # Оцениваем на тестовой выборке
   metrics = evaluate_model(model, test_samples)
   ```

4. **Сохранение в БД:**
   ```sql
   INSERT INTO model_versions (
       model_name, version, model_type, model_path,
       model_size_bytes, model_hash,
       metadata, accuracy, precision, recall, f1_score,
       validation_accuracy, test_accuracy, performance_metrics,
       training_data_hash, training_data_size,
       status, is_production, is_active,
       trained_by, parent_version_id
   ) VALUES (
       'vision_ai',
       'v1.1.0',
       'pytorch',
       'storage/models/vision_ai/v1.1.0/',
       45678901,
       'a1b2c3d4e5f6...',
       '{"architecture": {...}, "training": {...}}'::jsonb,
       0.95, 0.94, 0.92, 0.93,
       0.94, 0.93,
       '{"roc_auc": 0.98}'::jsonb,
       'training_data_hash',
       10000,
       'testing',
       false,
       false,
       1,  -- trained_by (admin user)
       123  -- parent_version_id (v1.0.0)
   );
   ```

5. **Сохранение метаданных:**
   ```python
   # Сохраняем metadata.json
   with open(f"{model_dir}metadata.json", "w") as f:
       json.dump(metadata, f, indent=2)
   ```

---

### 2. Тестирование модели

**Процесс:**

1. **Статус:** `status = 'testing'`
2. **Тестирование на реальных данных:**
   - Использование небольшого процента трафика (например, 5%)
   - Сравнение с текущей production моделью
   - Сбор метрик производительности

3. **Мониторинг:**
   ```python
   # Сравниваем метрики
   old_model_metrics = get_production_model_metrics()
   new_model_metrics = get_testing_model_metrics()
   
   if new_model_metrics['accuracy'] > old_model_metrics['accuracy']:
       # Модель лучше - можно активировать
       pass
   ```

---

### 3. Активация модели в production

**Процесс:**

1. **Деактивация старой версии:**
   ```sql
   UPDATE model_versions
   SET is_production = false,
       is_active = false,
       deprecated_at = NOW()
   WHERE model_name = 'vision_ai'
     AND is_production = true;
   ```

2. **Активация новой версии:**
   ```sql
   UPDATE model_versions
   SET status = 'active',
       is_production = true,
       is_active = true,
       activated_at = NOW()
   WHERE model_name = 'vision_ai'
     AND version = 'v1.1.0';
   ```

3. **Обновление симлинка:**
   ```bash
   cd storage/models/vision_ai/
   rm current
   ln -s v1.1.0 current
   ```

4. **Конвертация в ONNX (опционально):**
   ```python
   # Конвертируем PyTorch модель в ONNX для production
   onnx_model = convert_to_onnx(model)
   onnx_path = f"{model_dir}model.onnx"
   torch.onnx.export(model, dummy_input, onnx_path)
   
   # Обновляем metadata
   metadata['deployment']['onnx_available'] = true
   metadata['deployment']['onnx_path'] = "model.onnx"
   ```

---

### 4. A/B тестирование

**Процесс:**

1. **Включение A/B теста:**
   ```sql
   UPDATE model_versions
   SET ab_test_enabled = true,
       ab_test_started_at = NOW(),
       ab_test_ends_at = NOW() + INTERVAL '7 days',
       ab_test_traffic_percentage = 10
   WHERE model_name = 'vision_ai'
     AND version = 'v1.1.0';
   ```

2. **Распределение трафика:**
   ```python
   # Псевдокод
   def select_model(user_id, model_name):
       # Проверяем A/B тест
       ab_test_model = db.query(model_versions).filter(
           model_versions.model_name == model_name,
           model_versions.ab_test_enabled == true,
           model_versions.ab_test_ends_at > NOW()
       ).first()
       
       if ab_test_model:
           # Распределяем трафик по user_id
           if hash(f"{user_id}_{model_name}") % 100 < ab_test_model.ab_test_traffic_percentage:
               return ab_test_model
       
       # Возвращаем production модель
       return db.query(model_versions).filter(
           model_versions.model_name == model_name,
           model_versions.is_production == true
       ).first()
   ```

3. **Сбор метрик:**
   - Сравнение метрик между A и B версиями
   - Анализ результатов через 7 дней
   - Принятие решения об активации

---

## 🔍 Загрузка и использование моделей

### Загрузка модели:

```python
# Псевдокод
def load_model(model_name, version=None, use_onnx=True):
    """
    Загружает модель из файловой системы
    
    Args:
        model_name: Имя модели (vision_ai, extraction, etc.)
        version: Версия модели (если None - загружает активную)
        use_onnx: Использовать ONNX версию если доступна
    
    Returns:
        model: Загруженная модель
        model_version: Запись из БД
    """
    # Получаем информацию из БД
    if version is None:
        model_version = db.query(model_versions).filter(
            model_versions.model_name == model_name,
            model_versions.is_active == true
        ).first()
    else:
        model_version = db.query(model_versions).filter(
            model_versions.model_name == model_name,
            model_versions.version == version
        ).first()
    
    if not model_version:
        raise ValueError(f"Model {model_name} version {version} not found")
    
    # Определяем путь к модели
    if use_onnx and model_version.metadata.get('deployment', {}).get('onnx_available'):
        model_path = os.path.join(model_version.model_path, "model.onnx")
        # Загружаем ONNX модель
        import onnxruntime
        model = onnxruntime.InferenceSession(model_path)
    else:
        model_path = os.path.join(model_version.model_path, "model.pt")
        # Загружаем PyTorch модель
        model = torch.load(model_path)
        model.eval()
    
    return model, model_version
```

### Использование модели:

```python
# Псевдокод
def analyze_document(document_image):
    # Загружаем модели
    vision_model, vision_version = load_model('vision_ai')
    extraction_model, extraction_version = load_model('extraction')
    authenticity_model, authenticity_version = load_model('authenticity')
    
    # Анализ
    visual_result = vision_model.predict(document_image)
    extraction_result = extraction_model.extract(document_image)
    authenticity_result = authenticity_model.assess(
        metadata=document.metadata,
        visual=visual_result
    )
    
    return {
        "visual_analysis": visual_result,
        "extracted_data": extraction_result,
        "authenticity": authenticity_result,
        "model_versions": {
            "vision_ai": vision_version.version,
            "extraction": extraction_version.version,
            "authenticity": authenticity_version.version
        }
    }
```

---

## 📊 Мониторинг моделей

### Метрики для отслеживания:

1. **Производительность:**
   - Время инференса (ms)
   - Использование памяти (MB)
   - Загрузка CPU/GPU (%)

2. **Качество:**
   - Точность на реальных данных
   - Количество ошибок
   - Confidence scores распределение

3. **Использование:**
   - Количество запросов в день
   - Распределение по типам документов
   - Топ банков по использованию

### API для мониторинга:

```
GET /api/v1/models/versions
GET /api/v1/models/{model_name}/versions
GET /api/v1/models/{model_name}/versions/{version}/metrics
GET /api/v1/models/{model_name}/current
```

---

## 🔄 Откат модели (Rollback)

### Процесс отката:

1. **Определение проблемы:**
   - Падение метрик качества
   - Увеличение ошибок
   - Проблемы с производительностью

2. **Откат к предыдущей версии:**
   ```sql
   -- Деактивируем текущую версию
   UPDATE model_versions
   SET is_production = false,
       is_active = false,
       status = 'deprecated',
       deprecated_at = NOW()
   WHERE model_name = 'vision_ai'
     AND is_production = true;
   
   -- Активируем предыдущую версию
   UPDATE model_versions
   SET is_production = true,
       is_active = true,
       status = 'active',
       activated_at = NOW()
   WHERE model_name = 'vision_ai'
     AND version = 'v1.0.0';
   ```

3. **Обновление симлинка:**
   ```bash
   cd storage/models/vision_ai/
   rm current
   ln -s v1.0.0 current
   ```

---

## 🗑️ Архивация старых версий

### Стратегия:

1. **Автоматическая архивация:**
   - Версии старше 6 месяцев автоматически помечаются как `archived`
   - Файлы остаются на диске (для возможности отката)

2. **Ручное удаление:**
   - Админы могут удалить старые версии вручную
   - Рекомендуется хранить последние 5 версий каждой модели

3. **Резервное копирование:**
   - Перед удалением создается резервная копия
   - Хранится в отдельном хранилище (S3, архив)

---

## ✅ Резюме

### Структура хранения:

1. ✅ **Файловая система** - `storage/models/{model_name}/{version}/`
2. ✅ **База данных** - таблица `model_versions` с метаданными
3. ✅ **Версионирование** - semantic versioning (v1.2.0)
4. ✅ **Симлинки** - `current` указывает на активную версию
5. ✅ **Метаданные** - `metadata.json` с полной информацией
6. ✅ **ONNX** - опциональная конвертация для production

### Процессы:

1. ✅ **Обучение** - создание новой версии модели
2. ✅ **Тестирование** - проверка качества на тестовых данных
3. ✅ **Активация** - развертывание в production
4. ✅ **A/B тестирование** - постепенное внедрение
5. ✅ **Мониторинг** - отслеживание метрик
6. ✅ **Откат** - возврат к предыдущей версии
7. ✅ **Архивация** - управление старыми версиями

---

**Архитектура хранения ML моделей готова к реализации!**
