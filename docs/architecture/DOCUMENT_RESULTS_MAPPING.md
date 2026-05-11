# DOCUMENT_RESULTS_MAPPING.md - Маппинг результатов анализа в БД

**Дата:** 2025-12-14  
**Статус:** Детальное проектирование

---

## 🎯 Цель документа

Определить точное соответствие между форматом JSON результата анализа (из `AI_SYSTEM_DESIGN.md`) и структурой таблицы `documents` в базе данных (из `DATABASE_SCHEMA.md`).

---

## 📊 Структура хранения результатов

### Принцип: Комбинированный подход

**Основные поля** → Отдельные колонки в БД (для быстрого поиска и фильтрации)  
**Детальные данные** → JSONB поля (для гибкости и детализации)

---

## 🔄 Маппинг JSON → БД

### 1. Основные поля документа

| JSON поле | БД поле | Тип | Описание |
|-----------|---------|-----|----------|
| `document_id` | `document_id` | VARCHAR(50) | Публичный ID документа |
| `processing_timestamp` | `processing_completed_at` | TIMESTAMP | Время завершения обработки |
| `processing_time_ms` | `processing_time_ms` | INTEGER | Время обработки в мс |

---

### 2. Metadata Analysis

| JSON путь | БД поле | Тип | Описание |
|-----------|---------|-----|----------|
| `metadata_analysis.*` | `metadata_analysis` | JSONB | Полный объект метаданных |

**Структура JSONB:**
```json
{
    "producer": "Adobe Acrobat Pro",
    "creator": "Bank System",
    "creation_date": "2024-01-15T10:30:00",
    "modification_date": "2024-01-15T10:30:00",
    "pdf_version": "1.7",
    "is_suspicious": false,
    "anomalies": [],
    "metadata_score": 0.95
}
```

**Использование:**
- Поиск по `metadata_analysis->>'producer'`
- Фильтрация по `metadata_analysis->>'is_suspicious'`
- Сортировка по `metadata_analysis->>'metadata_score'`

---

### 3. Visual Analysis

| JSON путь | БД поле | Тип | Описание |
|-----------|---------|-----|----------|
| `visual_analysis.*` | `visual_analysis` | JSONB | Полный объект визуального анализа |

**Структура JSONB:**
```json
{
    "has_anomalies": true,
    "anomaly_score": 0.75,
    "anomaly_types": [
        {
            "type": "font_anomaly",
            "confidence": 0.82,
            "location": {"x": 100, "y": 200, "width": 150, "height": 30}
        }
    ],
    "manipulation_detected": false,
    "visual_authenticity_score": 0.25
}
```

**Использование:**
- Поиск аномалий: `visual_analysis->>'has_anomalies' = 'true'`
- Фильтрация по типу: `visual_analysis->'anomaly_types' @> '[{"type": "font_anomaly"}]'`

---

### 4. Extracted Data

| JSON путь | БД поле (основное) | БД поле (детали) | Тип |
|-----------|-------------------|------------------|-----|
| `extracted_data.amount.value` | `extracted_amount` | `extracted_data->'amount'` | NUMERIC(15,2) |
| `extracted_data.amount.currency` | `extracted_currency` | `extracted_data->'amount'->>'currency'` | VARCHAR(10) |
| `extracted_data.date_time.date` | `extracted_date` | `extracted_data->'date_time'` | DATE |
| `extracted_data.date_time.time` | `extracted_time` | `extracted_data->'date_time'` | TIME |
| `extracted_data.bank.name` | `extracted_bank` | `extracted_data->'bank'` | VARCHAR(100) |
| `extracted_data.recipient.name` | `extracted_recipient` | `extracted_data->'recipient'` | VARCHAR(255) |
| `extracted_data.sender.cardholder_name` | `extracted_sender` | `extracted_data->'sender'` | VARCHAR(255) |
| `extracted_data.payment_status.status` | `extracted_payment_status` | `extracted_data->'payment_status'` | VARCHAR(50) |
| `extracted_data.transaction_id.value` | `extracted_transaction_id` | `extracted_data->'transaction_id'` | VARCHAR(100) |
| `extracted_data.*` | - | `extracted_data` | JSONB |

**Структура JSONB `extracted_data`:**
```json
{
    "recipient": {
        "name": "ООО 'Магазин Продукты'",
        "inn": null,
        "importance": "important",
        "status": "partial",
        "confidence": 0.95
    },
    "sender": {
        "cardholder_name": "ИВАНОВ ИВАН ИВАНОВИЧ",
        "card_number": "****1234",
        "card_type": "MIR",
        "importance": "important",
        "status": "extracted",
        "confidence": 0.92
    },
    "payment_status": {
        "status": "Успешно",
        "authorization_code": "A12345",
        "importance": "critical",
        "status": "extracted",
        "confidence": 0.98
    },
    "amount": {
        "value": 1234.56,
        "currency": "RUB",
        "formatted": "1 234,56 ₽",
        "importance": "critical",
        "status": "extracted",
        "confidence": 0.99
    },
    "date_time": {
        "date": "2024-01-15",
        "time": "14:30:25",
        "datetime": "2024-01-15T14:30:25",
        "importance": "critical",
        "status": "extracted",
        "confidence": 0.97
    },
    "bank": {
        "name": "Сбербанк",
        "confidence": 0.94,
        "importance": "optional",
        "status": "extracted"
    },
    "transaction_id": {
        "value": "TXN123456789",
        "confidence": 0.91,
        "importance": "optional",
        "status": "extracted"
    }
}
```

**Использование:**
- Быстрый поиск по основным полям: `WHERE extracted_amount > 1000`
- Детальный поиск: `WHERE extracted_data->'recipient'->>'status' = 'partial'`
- Фильтрация по уверенности: `WHERE (extracted_data->'amount'->>'confidence')::numeric > 0.9`

---

### 5. Extraction Summary

| JSON путь | БД поле | Тип | Описание |
|-----------|---------|-----|----------|
| `extraction_summary.*` | `extraction_summary` | JSONB | Сводка по извлечению полей |

**Структура JSONB:**
```json
{
    "critical_fields": {
        "total": 3,
        "extracted": 3,
        "missing": 0,
        "all_extracted": true
    },
    "important_fields": {
        "total": 2,
        "extracted": 1,
        "partial": 1,
        "missing": 0
    },
    "overall_confidence": 0.95,
    "can_proceed": true
}
```

**Использование:**
- Проверка полноты: `extraction_summary->'critical_fields'->>'all_extracted' = 'true'`
- Фильтрация по уверенности: `(extraction_summary->>'overall_confidence')::numeric > 0.9`

---

### 6. Authenticity Assessment

| JSON путь | БД поле (основное) | БД поле (детали) | Тип |
|-----------|-------------------|------------------|-----|
| `authenticity.status` | `authenticity_status` | `authenticity` (JSONB) | VARCHAR(20) |
| `authenticity.score` | `authenticity_score` | `authenticity->>'score'` | NUMERIC(5,4) |
| `authenticity.breakdown.*` | - | `authenticity` (JSONB) | JSONB |
| `authenticity.explanation.*` | - | `authenticity` (JSONB) | JSONB |

**Примечание:** В таблице `documents` нет отдельного поля `authenticity` (JSONB). Нужно добавить или хранить в `explainability_data`.

**Рекомендация:** Добавить поле `authenticity_details JSONB` для хранения полного объекта `authenticity` из JSON.

**Структура JSONB `authenticity_details`:**
```json
{
    "status": "SUSPICIOUS",
    "score": 0.65,
    "breakdown": {
        "metadata_score": 0.80,
        "visual_score": 0.50,
        "final_score": 0.65
    },
    "explanation": {
        "main_reasons": [
            {
                "reason": "Обнаружены визуальные аномалии",
                "details": "Несоответствие шрифтов в области получателя",
                "impact": "high",
                "evidence": {
                    "type": "visual_anomaly",
                    "location": {"x": 100, "y": 200, "width": 150, "height": 30}
                }
            }
        ],
        "visual_heatmap": "base64_encoded_image"
    }
}
```

---

### 7. Explainability Data

| JSON путь | БД поле | Тип | Описание |
|-----------|---------|-----|----------|
| `authenticity.explanation.*` | `explainability_data` | JSONB | Данные для объяснимости |

**Структура JSONB:**
```json
{
    "shap_values": {...},
    "lime_explanation": {...},
    "attention_weights": {...},
    "gradcam_heatmap": "base64_encoded_image",
    "feature_importance": {...},
    "explanation_text": "Основные причины оценки подлинности..."
}
```

**Использование:**
- Поиск по объяснениям: `explainability_data->>'explanation_text' ILIKE '%аномалия%'`
- Доступ к heatmap: `explainability_data->>'gradcam_heatmap'`

---

### 8. Learning Feedback

| JSON путь | БД поле | Тип | Описание |
|-----------|---------|-----|----------|
| `learning_feedback.*` | `learning_feedback` | JSONB | Данные для обучения |

**Структура JSONB:**
```json
{
    "will_be_used_for_training": true,
    "requires_labeling": false,
    "confidence_sufficient": true,
    "explanation_insights": [
        {
            "type": "uncertain_field",
            "field": "recipient.inn",
            "suggestion": "Требуется больше примеров с ИНН"
        }
    ]
}
```

**Использование:**
- Поиск документов для обучения: `learning_feedback->>'will_be_used_for_training' = 'true'`
- Поиск документов, требующих разметки: `learning_feedback->>'requires_labeling' = 'true'`

---

### 9. OCR Results

| JSON путь | БД поле | Тип | Описание |
|-----------|---------|-----|----------|
| - | `ocr_results` | JSONB | Результаты от разных OCR движков |
| - | `ocr_text` | TEXT | Извлеченный текст (для FTS) |
| - | `ocr_confidence` | NUMERIC(5,4) | Общая уверенность OCR |
| - | `ocr_engine_used` | VARCHAR(50) | Использованный движок |

**Структура JSONB `ocr_results`:**
```json
{
    "tesseract": {
        "text": "Полный текст...",
        "confidence": 0.92,
        "words": [...],
        "lines": [...]
    },
    "easyocr": {
        "text": "Полный текст...",
        "confidence": 0.88,
        "words": [...]
    },
    "paddleocr": {
        "text": "Полный текст...",
        "confidence": 0.90,
        "words": [...]
    },
    "combined": {
        "text": "Объединенный текст...",
        "confidence": 0.93,
        "source": "ensemble"
    }
}
```

**Использование:**
- Полнотекстовый поиск: `WHERE to_tsvector('russian', ocr_text) @@ to_tsquery('чек')`
- Поиск по движку: `ocr_engine_used = 'tesseract'`
- Доступ к деталям: `ocr_results->'tesseract'->'words'`

---

## 🔧 Обновление схемы БД

### Необходимые изменения:

**1. Добавить поле `authenticity_details`:**

```sql
ALTER TABLE documents ADD COLUMN authenticity_details JSONB;

-- GIN индекс для быстрого поиска
CREATE INDEX idx_documents_authenticity_details_gin ON documents USING GIN(authenticity_details);
```

**2. Обновить CHECK constraint:**

```sql
-- Обновить constraint для проверки согласованности
ALTER TABLE documents DROP CONSTRAINT documents_authenticity_check;
ALTER TABLE documents ADD CONSTRAINT documents_authenticity_check CHECK (
    (authenticity_status IS NULL AND authenticity_score IS NULL AND authenticity_details IS NULL) OR
    (authenticity_status IS NOT NULL AND authenticity_score IS NOT NULL)
);
```

---

## 📝 Примеры запросов

### 1. Поиск документов с низкой уверенностью в подлинности:

```sql
SELECT 
    document_id,
    authenticity_status,
    authenticity_score,
    extracted_bank,
    extracted_date
FROM documents
WHERE authenticity_score < 0.7
  AND status = 'completed'
ORDER BY authenticity_score ASC;
```

### 2. Поиск документов с частичным извлечением полей:

```sql
SELECT 
    document_id,
    extracted_data->'recipient'->>'status' as recipient_status,
    extracted_data->'sender'->>'status' as sender_status,
    extraction_summary->>'overall_confidence' as overall_confidence
FROM documents
WHERE extraction_summary->'critical_fields'->>'all_extracted' = 'false'
  AND status = 'completed';
```

### 3. Поиск документов по тексту чека:

```sql
SELECT 
    document_id,
    extracted_bank,
    extracted_date,
    ts_rank(to_tsvector('russian', ocr_text), query) as rank
FROM documents, to_tsquery('russian', 'чек & банк') query
WHERE to_tsvector('russian', ocr_text) @@ query
  AND status = 'completed'
ORDER BY rank DESC;
```

### 4. Поиск документов с визуальными аномалиями:

```sql
SELECT 
    document_id,
    authenticity_status,
    visual_analysis->>'anomaly_score' as anomaly_score,
    visual_analysis->'anomaly_types' as anomaly_types
FROM documents
WHERE visual_analysis->>'has_anomalies' = 'true'
  AND status = 'completed'
ORDER BY (visual_analysis->>'anomaly_score')::numeric DESC;
```

### 5. Получение полного результата анализа:

```sql
SELECT 
    document_id,
    authenticity_status,
    authenticity_score,
    authenticity_details,
    metadata_analysis,
    visual_analysis,
    extracted_data,
    extraction_summary,
    explainability_data,
    ocr_results,
    learning_feedback
FROM documents
WHERE document_id = 'doc_12345';
```

---

## 🔄 Преобразование JSON → БД

### Алгоритм сохранения результата:

```python
# Псевдокод
def save_analysis_result(document_id, json_result):
    document = db.query(documents).filter(
        documents.document_id == document_id
    ).first()
    
    # Основные поля
    document.authenticity_status = json_result['authenticity']['status'].lower()
    document.authenticity_score = Decimal(json_result['authenticity']['score'])
    document.authenticity_details = json_result['authenticity']  # Полный объект
    
    # Извлеченные данные (основные поля)
    document.extracted_amount = Decimal(json_result['extracted_data']['amount']['value'])
    document.extracted_currency = json_result['extracted_data']['amount']['currency']
    document.extracted_date = parse_date(json_result['extracted_data']['date_time']['date'])
    document.extracted_time = parse_time(json_result['extracted_data']['date_time']['time'])
    document.extracted_bank = json_result['extracted_data']['bank']['name']
    document.extracted_recipient = json_result['extracted_data']['recipient']['name']
    document.extracted_sender = json_result['extracted_data']['sender']['cardholder_name']
    document.extracted_payment_status = json_result['extracted_data']['payment_status']['status']
    document.extracted_transaction_id = json_result['extracted_data']['transaction_id']['value']
    
    # JSONB поля
    document.metadata_analysis = json_result['metadata_analysis']
    document.visual_analysis = json_result['visual_analysis']
    document.extracted_data = json_result['extracted_data']
    document.extraction_summary = json_result['extraction_summary']
    document.explainability_data = json_result['authenticity']['explanation']  # Из authenticity
    document.learning_feedback = json_result['learning_feedback']
    
    # OCR результаты
    document.ocr_results = json_result.get('ocr_results', {})
    document.ocr_text = extract_combined_text(json_result['ocr_results'])
    document.ocr_confidence = calculate_avg_confidence(json_result['ocr_results'])
    document.ocr_engine_used = determine_best_engine(json_result['ocr_results'])
    
    # Время обработки
    document.processing_completed_at = parse_timestamp(json_result['processing_timestamp'])
    document.processing_time_ms = json_result['processing_time_ms']
    document.status = 'completed'
    
    db.commit()
```

---

## 🔄 Преобразование БД → JSON

### Алгоритм получения результата:

```python
# Псевдокод
def get_analysis_result(document_id):
    document = db.query(documents).filter(
        documents.document_id == document_id
    ).first()
    
    # Формируем JSON результат
    result = {
        "document_id": document.document_id,
        "processing_timestamp": document.processing_completed_at.isoformat(),
        "processing_time_ms": document.processing_time_ms,
        
        "metadata_analysis": document.metadata_analysis,
        "visual_analysis": document.visual_analysis,
        "extracted_data": document.extracted_data,
        "extraction_summary": document.extraction_summary,
        
        "authenticity": document.authenticity_details or {
            "status": document.authenticity_status.upper(),
            "score": float(document.authenticity_score),
            "breakdown": {
                "metadata_score": document.metadata_analysis.get('metadata_score', 0),
                "visual_score": document.visual_analysis.get('visual_authenticity_score', 0),
                "final_score": float(document.authenticity_score)
            },
            "explanation": document.explainability_data or {}
        },
        
        "learning_feedback": document.learning_feedback,
        "ocr_results": document.ocr_results
    }
    
    return result
```

---

## ✅ Резюме

### Структура хранения:

1. ✅ **Основные поля** - отдельные колонки для быстрого поиска
2. ✅ **Детальные данные** - JSONB поля для гибкости
3. ✅ **Маппинг** - четкое соответствие JSON ↔ БД
4. ✅ **Индексы** - GIN индексы для JSONB полей
5. ✅ **Полнотекстовый поиск** - по OCR тексту

### Необходимые изменения:

- ⚠️ **Добавить поле `authenticity_details JSONB`** в таблицу `documents`
- ✅ Обновить CHECK constraint для согласованности

---

**Маппинг результатов анализа готов к реализации!**
