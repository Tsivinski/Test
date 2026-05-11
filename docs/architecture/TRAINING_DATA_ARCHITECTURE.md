# TRAINING_DATA_ARCHITECTURE.md - Архитектура хранения данных для обучения

**Дата:** 2025-12-14  
**Статус:** Детальное проектирование

---

## 🎯 Цель документа

Определить полную архитектуру хранения данных для обучения ML моделей: структуру таблицы, хранение изображений, связь с документами и разметкой, процесс подготовки данных, использование в обучении.

---

## 📊 Структура хранения training data

### Принцип хранения:

**Данные для обучения** хранятся в таблице `training_data` и связаны с:
- `documents` - исходный документ
- `document_labels` - разметка документа
- Файловая система - изображения для обучения

---

## 🗄️ Схема базы данных

### Таблица `training_data`

**Полная схема:**

```sql
CREATE TABLE training_data (
    id SERIAL PRIMARY KEY,
    
    -- Связи
    document_id INTEGER NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    label_id INTEGER REFERENCES document_labels(id) ON DELETE SET NULL,
    
    -- Данные для обучения
    features JSONB NOT NULL,  -- Извлеченные признаки (векторы признаков)
    image_path TEXT NOT NULL,  -- Путь к изображению для обучения
    metadata_features JSONB,  -- Признаки из метаданных PDF
    
    -- Разметка
    label VARCHAR(20) NOT NULL CHECK (label IN ('original', 'fake', 'unknown')),
    label_source VARCHAR(20) NOT NULL CHECK (label_source IN ('manual', 'auto', 'corrected')),
    
    -- Качество данных
    quality_score NUMERIC(5, 4),  -- Оценка качества данных (0.0-1.0)
    is_verified BOOLEAN DEFAULT false,  -- Проверены ли данные экспертом
    verified_by INTEGER REFERENCES users(id),  -- Кто проверил
    verified_at TIMESTAMP,
    
    -- Использование в обучении
    used_in_training BOOLEAN DEFAULT false,
    training_runs INTEGER DEFAULT 0,  -- Сколько раз использовались в обучении
    last_used_in_training_at TIMESTAMP,
    used_in_model_versions INTEGER[],  -- ID версий моделей, где использовались
    
    -- Метаданные
    created_at TIMESTAMP NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMP NOT NULL DEFAULT NOW(),
    
    -- Ограничения
    CONSTRAINT training_data_quality_score_check CHECK (
        quality_score IS NULL OR (quality_score >= 0.0 AND quality_score <= 1.0)
    )
);

-- Индексы
CREATE INDEX idx_training_data_document_id ON training_data(document_id);
CREATE INDEX idx_training_data_label_id ON training_data(label_id) WHERE label_id IS NOT NULL;
CREATE INDEX idx_training_data_label ON training_data(label);
CREATE INDEX idx_training_data_label_source ON training_data(label_source);
CREATE INDEX idx_training_data_is_verified ON training_data(is_verified);
CREATE INDEX idx_training_data_verified_by ON training_data(verified_by) WHERE verified_by IS NOT NULL;
CREATE INDEX idx_training_data_used_in_training ON training_data(used_in_training);
CREATE INDEX idx_training_data_quality_score ON training_data(quality_score);
CREATE INDEX idx_training_data_created_at ON training_data(created_at);

-- GIN индексы для JSONB полей
CREATE INDEX idx_training_data_features_gin ON training_data USING GIN(features);
CREATE INDEX idx_training_data_metadata_features_gin ON training_data USING GIN(metadata_features);

-- Композитные индексы
CREATE INDEX idx_training_data_label_verified ON training_data(label, is_verified) 
    WHERE is_verified = true;
CREATE INDEX idx_training_data_label_quality ON training_data(label, quality_score) 
    WHERE quality_score >= 0.7;
CREATE INDEX idx_training_data_unused_quality ON training_data(quality_score, used_in_training) 
    WHERE used_in_training = false AND quality_score >= 0.8;
```

---

## 📁 Хранение изображений для обучения

### Структура директорий:

**Вариант 1: Использование изображений из documents (рекомендуется)**

Изображения хранятся в структуре документов:
```
storage/documents/{company_id}/{user_id}/{document_id}/
├── pages/
│   ├── page_001.png                # Используется для обучения
│   └── page_001_processed.png      # Обработанное изображение
```

**Связь:**
- `training_data.image_path` → `storage/documents/{company_id}/{user_id}/{document_id}/pages/page_001.png`
- Или ссылка на обработанное изображение: `page_001_processed.png`

**Преимущества:**
- ✅ Нет дублирования файлов
- ✅ Экономия места
- ✅ Связь с исходным документом

**Вариант 2: Отдельное хранилище для обучения (опционально)**

Если нужна отдельная структура:
```
storage/training/
└── {document_id}/
    ├── image.png                    # Изображение для обучения
    ├── features.json                # Извлеченные признаки
    └── metadata.json                # Метаданные
```

**Рекомендация:** Использовать Вариант 1 (изображения из documents)

---

## 🔄 Процесс создания training data

### 1. Автоматическое создание при обработке документа

**Алгоритм:**

```python
# Псевдокод
def create_training_data_from_document(document_id):
    """
    Создает запись training_data из обработанного документа
    """
    document = db.query(documents).filter(
        documents.id == document_id
    ).first()
    
    # Проверяем, есть ли разметка
    label = db.query(document_labels).filter(
        document_labels.document_id == document_id,
        document_labels.is_current == true
    ).first()
    
    if not label:
        # Нет разметки - пропускаем
        return None
    
    # Извлекаем признаки
    features = extract_features(document)
    metadata_features = extract_metadata_features(document.metadata_analysis)
    
    # Определяем путь к изображению
    image_path = document.image_path or f"{document.file_path}/pages/page_001.png"
    
    # Вычисляем качество данных
    quality_score = calculate_quality_score(
        document.authenticity_confidence,
        document.extraction_summary.get('overall_confidence', 0),
        label.confidence
    )
    
    # Определяем источник разметки
    label_source = 'manual' if label.labeled_by else 'auto'
    
    # Создаем запись training_data
    training_data = training_data(
        document_id=document_id,
        label_id=label.id,
        features=features,
        image_path=image_path,
        metadata_features=metadata_features,
        label=label.label,
        label_source=label_source,
        quality_score=quality_score,
        is_verified=label.confidence >= 80,  # Автоматическая верификация при высокой уверенности
        verified_by=label.labeled_by if label.confidence >= 80 else None,
        verified_at=label.created_at if label.confidence >= 80 else None
    )
    
    db.add(training_data)
    db.commit()
    
    return training_data
```

### 2. Извлечение признаков (features)

**Структура features JSONB:**

```json
{
    "visual_features": {
        "image_embedding": [0.123, 0.456, ...],  // Вектор признаков изображения
        "image_size": [224, 224],
        "image_hash": "a1b2c3d4..."
    },
    "ocr_features": {
        "text_embedding": [0.789, 0.012, ...],  // Вектор признаков текста
        "word_count": 150,
        "char_count": 1200,
        "language": "ru"
    },
    "layout_features": {
        "regions": [
            {"type": "header", "bbox": [10, 10, 200, 50]},
            {"type": "amount", "bbox": [100, 200, 300, 250]}
        ],
        "num_regions": 5
    },
    "metadata_features": {
        "producer": "Adobe Acrobat",
        "pdf_version": "1.7",
        "has_anomalies": false
    }
}
```

**Алгоритм извлечения:**

```python
# Псевдокод
def extract_features(document):
    """
    Извлекает признаки из документа для обучения
    """
    features = {
        "visual_features": {},
        "ocr_features": {},
        "layout_features": {},
        "metadata_features": {}
    }
    
    # Визуальные признаки
    if document.image_path:
        image = load_image(document.image_path)
        image_embedding = vision_model.encode(image)  # Вектор признаков
        features["visual_features"] = {
            "image_embedding": image_embedding.tolist(),
            "image_size": image.size,
            "image_hash": calculate_hash(image)
        }
    
    # OCR признаки
    if document.ocr_text:
        text_embedding = nlp_model.encode(document.ocr_text)
        features["ocr_features"] = {
            "text_embedding": text_embedding.tolist(),
            "word_count": len(document.ocr_text.split()),
            "char_count": len(document.ocr_text),
            "language": detect_language(document.ocr_text)
        }
    
    # Layout признаки
    if document.extracted_data:
        features["layout_features"] = extract_layout_features(document.extracted_data)
    
    # Метаданные признаки
    if document.metadata_analysis:
        features["metadata_features"] = extract_metadata_features(document.metadata_analysis)
    
    return features
```

### 3. Метаданные признаки (metadata_features)

**Структура metadata_features JSONB:**

```json
{
    "producer": "Adobe Acrobat Pro",
    "creator": "Bank System",
    "pdf_version": "1.7",
    "creation_date": "2024-01-15T10:30:00",
    "modification_date": "2024-01-15T10:30:00",
    "is_suspicious": false,
    "metadata_score": 0.95,
    "anomalies": []
}
```

---

## 🏷️ Разметка данных

### Источники разметки:

**1. Ручная разметка (manual):**
- Эксперты размечают документы через веб-интерфейс
- Высокая точность
- Используется для сложных случаев

**2. Автоматическая разметка (auto):**
- Пользователь подтверждает правильность извлеченных данных
- Система автоматически создает разметку
- Используется для простых случаев

**3. Исправленная разметка (corrected):**
- Эксперт исправляет автоматическую разметку
- Используется для улучшения качества данных

### Процесс разметки:

```python
# Псевдокод
def label_document(document_id, label, labeled_by, confidence=100):
    """
    Создает разметку документа
    """
    # Создаем запись в document_labels
    document_label = document_labels(
        document_id=document_id,
        label=label,
        labeled_by=labeled_by,
        confidence=confidence,
        is_current=true
    )
    
    # Помечаем старые разметки как неактуальные
    db.query(document_labels).filter(
        document_labels.document_id == document_id,
        document_labels.is_current == true
    ).update({"is_current": false})
    
    db.add(document_label)
    db.commit()
    
    # Создаем training_data если еще нет
    existing_training_data = db.query(training_data).filter(
        training_data.document_id == document_id
    ).first()
    
    if not existing_training_data:
        create_training_data_from_document(document_id)
    else:
        # Обновляем существующую запись
        existing_training_data.label = label
        existing_training_data.label_source = 'manual'
        existing_training_data.is_verified = confidence >= 80
        existing_training_data.verified_by = labeled_by
        existing_training_data.verified_at = NOW()
        db.commit()
    
    return document_label
```

---

## 📊 Качество данных

### Оценка качества (quality_score):

**Факторы:**

1. **Уверенность в подлинности** (authenticity_confidence)
2. **Уверенность в извлечении** (extraction_confidence)
3. **Уверенность разметчика** (label_confidence)
4. **Полнота данных** (completeness)
5. **Качество изображения** (image_quality)

**Алгоритм расчета:**

```python
# Псевдокод
def calculate_quality_score(document, label):
    """
    Вычисляет оценку качества данных для обучения
    """
    scores = []
    
    # Уверенность в подлинности
    if document.authenticity_confidence:
        scores.append(document.authenticity_confidence)
    
    # Уверенность в извлечении
    if document.extraction_summary:
        overall_confidence = document.extraction_summary.get('overall_confidence', 0)
        scores.append(overall_confidence)
    
    # Уверенность разметчика
    if label and label.confidence:
        scores.append(label.confidence / 100.0)  # Конвертируем из 0-100 в 0-1
    
    # Полнота данных
    if document.extraction_summary:
        critical_fields = document.extraction_summary.get('critical_fields', {})
        if critical_fields.get('all_extracted', False):
            scores.append(1.0)
        else:
            extracted = critical_fields.get('extracted', 0)
            total = critical_fields.get('total', 1)
            scores.append(extracted / total)
    
    # Качество изображения (из visual_analysis)
    if document.visual_analysis:
        # Предполагаем, что хорошее изображение имеет меньше аномалий
        anomaly_score = document.visual_analysis.get('anomaly_score', 0)
        image_quality = 1.0 - anomaly_score
        scores.append(image_quality)
    
    # Среднее значение всех факторов
    if scores:
        quality_score = sum(scores) / len(scores)
    else:
        quality_score = 0.5  # Среднее значение по умолчанию
    
    return round(quality_score, 4)
```

---

## 🔄 Использование данных в обучении

### Процесс подготовки данных для обучения:

**1. Выбор данных:**

```python
# Псевдокод
def select_training_data(model_name, min_quality=0.7, limit=10000):
    """
    Выбирает данные для обучения модели
    """
    training_samples = db.query(training_data).filter(
        training_data.is_verified == true,
        training_data.quality_score >= min_quality,
        training_data.used_in_training == false  # Новые данные
    ).limit(limit).all()
    
    return training_samples
```

**2. Подготовка датасета:**

```python
# Псевдокод
def prepare_dataset(training_samples):
    """
    Подготавливает датасет для обучения
    """
    dataset = {
        "images": [],
        "features": [],
        "labels": [],
        "metadata": []
    }
    
    for sample in training_samples:
        # Загружаем изображение
        image = load_image(sample.image_path)
        dataset["images"].append(image)
        
        # Извлекаем признаки
        dataset["features"].append(sample.features)
        
        # Метка
        label = 1 if sample.label == 'original' else 0  # Бинарная классификация
        dataset["labels"].append(label)
        
        # Метаданные
        dataset["metadata"].append({
            "document_id": sample.document_id,
            "quality_score": float(sample.quality_score),
            "label_source": sample.label_source
        })
    
    return dataset
```

**3. Обновление статуса использования:**

```python
# Псевдокод
def mark_as_used_in_training(training_data_ids, model_version_id):
    """
    Помечает данные как использованные в обучении
    """
    db.query(training_data).filter(
        training_data.id.in_(training_data_ids)
    ).update({
        "used_in_training": true,
        "training_runs": training_data.training_runs + 1,
        "last_used_in_training_at": NOW(),
        "used_in_model_versions": array_append(
            training_data.used_in_model_versions,
            model_version_id
        )
    })
    db.commit()
```

---

## 📈 Активное обучение (Active Learning)

### Выбор неопределенных примеров:

**Алгоритм:**

```python
# Псевдокод
def select_uncertain_examples_for_labeling(limit=100):
    """
    Выбирает примеры с низкой уверенностью для разметки экспертом
    """
    # Находим документы с низкой уверенностью
    uncertain_documents = db.query(documents).filter(
        documents.authenticity_confidence < 0.7,
        documents.status == 'completed',
        ~exists().where(
            training_data.document_id == documents.id
        )  # Еще не размечены
    ).limit(limit).all()
    
    return uncertain_documents
```

---

## 🔍 Поиск и фильтрация training data

### Примеры запросов:

**1. Найти неиспользованные данные высокого качества:**

```sql
SELECT *
FROM training_data
WHERE used_in_training = false
  AND quality_score >= 0.8
  AND is_verified = true
ORDER BY quality_score DESC
LIMIT 1000;
```

**2. Найти данные для конкретной модели:**

```sql
SELECT *
FROM training_data
WHERE label = 'original'
  AND is_verified = true
  AND quality_score >= 0.7
  AND (used_in_model_versions IS NULL OR 
       NOT (model_version_id = ANY(used_in_model_versions)))
ORDER BY created_at DESC;
```

**3. Статистика по данным:**

```sql
SELECT 
    label,
    COUNT(*) as total,
    COUNT(*) FILTER (WHERE is_verified = true) as verified,
    COUNT(*) FILTER (WHERE used_in_training = true) as used,
    AVG(quality_score) as avg_quality
FROM training_data
GROUP BY label;
```

---

## 🗑️ Очистка данных

### Стратегия очистки:

**1. Удаление низкокачественных данных:**
- Данные с `quality_score < 0.3` и `is_verified = false`
- Старше 6 месяцев без использования

**2. Архивация старых данных:**
- Данные, использованные более 5 раз
- Старше 1 года

**Алгоритм:**

```python
# Псевдокод
def cleanup_training_data():
    """
    Очищает низкокачественные и старые данные
    """
    # Удаляем низкокачественные неверифицированные данные
    deleted = db.query(training_data).filter(
        training_data.quality_score < 0.3,
        training_data.is_verified == false,
        training_data.created_at < NOW() - INTERVAL '6 months'
    ).delete()
    
    # Архивируем старые данные (помечаем как archived)
    archived = db.query(training_data).filter(
        training_data.training_runs >= 5,
        training_data.created_at < NOW() - INTERVAL '1 year'
    ).update({"status": "archived"})
    
    db.commit()
    
    return {"deleted": deleted, "archived": archived}
```

---

## ✅ Резюме

### Структура хранения:

1. ✅ **Таблица БД** - `training_data` с полной схемой
2. ✅ **Изображения** - используются из структуры documents
3. ✅ **Признаки** - хранятся в JSONB (features, metadata_features)
4. ✅ **Разметка** - связь с `document_labels`
5. ✅ **Качество** - оценка качества данных (quality_score)

### Процессы:

1. ✅ **Создание** - автоматическое при обработке документа
2. ✅ **Разметка** - ручная, автоматическая, исправленная
3. ✅ **Оценка качества** - автоматический расчет quality_score
4. ✅ **Использование** - подготовка данных для обучения
5. ✅ **Активное обучение** - выбор неопределенных примеров
6. ✅ **Очистка** - удаление низкокачественных данных

---

**Архитектура хранения training data готова к реализации!**

