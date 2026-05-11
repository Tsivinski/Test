# BANK_TEMPLATES_ARCHITECTURE.md - Архитектура хранения банковских шаблонов

**Дата:** 2025-12-14  
**Статус:** Детальное проектирование

---

## 🎯 Цель документа

Определить полную архитектуру хранения банковских шаблонов: структуру шаблонов, хранение примеров, процесс создания и обновления, использование для template matching, адаптация к новым банкам.

---

## 📊 Назначение банковских шаблонов

### Цели использования:

1. **Template Matching** - быстрое определение банка по структуре чека
2. **Извлечение данных** - использование шаблона для точного извлечения полей
3. **Валидация** - проверка соответствия чека шаблону банка
4. **Few-shot learning** - быстрое обучение на малом количестве примеров (10-20)

---

## 🗄️ Схема базы данных

### Таблица `bank_templates`

**Полная схема:**

```sql
CREATE TABLE bank_templates (
    id SERIAL PRIMARY KEY,
    
    -- Идентификация банка
    bank_name VARCHAR(100) NOT NULL UNIQUE,
    bank_code VARCHAR(50),  -- Код банка (БИК, SWIFT и т.д.)
    bank_alias VARCHAR(100)[],  -- Альтернативные названия банка
    
    -- Шаблон
    template_data JSONB NOT NULL,  -- Структура шаблона банка
    template_version INTEGER DEFAULT 1,  -- Версия шаблона
    
    -- Примеры
    sample_images JSONB,  -- Пути к примерам изображений
    sample_pdfs JSONB,  -- Пути к примерам PDF
    sample_count INTEGER DEFAULT 0,  -- Количество примеров
    
    -- Статистика использования
    usage_count INTEGER DEFAULT 0,
    last_used_at TIMESTAMP,
    success_rate NUMERIC(5, 4),  -- Процент успешных определений (0.0-1.0)
    match_confidence_avg NUMERIC(5, 4),  -- Средняя уверенность совпадения
    
    -- Адаптация к новым банкам
    examples_required INTEGER DEFAULT 10,  -- Минимум примеров для создания шаблона
    examples_collected INTEGER DEFAULT 0,  -- Собрано примеров
    is_learning BOOLEAN DEFAULT false,  -- В процессе обучения
    learning_started_at TIMESTAMP,
    
    -- Метаданные
    created_at TIMESTAMP NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMP NOT NULL DEFAULT NOW(),
    created_by INTEGER REFERENCES users(id),
    is_active BOOLEAN DEFAULT true,
    
    -- Ограничения
    CONSTRAINT bank_templates_success_rate_check CHECK (
        success_rate IS NULL OR (success_rate >= 0.0 AND success_rate <= 1.0)
    ),
    CONSTRAINT bank_templates_match_confidence_check CHECK (
        match_confidence_avg IS NULL OR (match_confidence_avg >= 0.0 AND match_confidence_avg <= 1.0)
    )
);

-- Индексы
CREATE INDEX idx_bank_templates_bank_name ON bank_templates(bank_name);
CREATE INDEX idx_bank_templates_bank_code ON bank_templates(bank_code) WHERE bank_code IS NOT NULL;
CREATE INDEX idx_bank_templates_is_active ON bank_templates(is_active) WHERE is_active = true;
CREATE INDEX idx_bank_templates_is_learning ON bank_templates(is_learning) WHERE is_learning = true;
CREATE INDEX idx_bank_templates_usage_count ON bank_templates(usage_count);
CREATE INDEX idx_bank_templates_success_rate ON bank_templates(success_rate) WHERE success_rate IS NOT NULL;
CREATE INDEX idx_bank_templates_last_used_at ON bank_templates(last_used_at);

-- GIN индексы
CREATE INDEX idx_bank_templates_template_data_gin ON bank_templates USING GIN(template_data);
CREATE INDEX idx_bank_templates_bank_alias_gin ON bank_templates USING GIN(bank_alias);

-- Композитные индексы
CREATE INDEX idx_bank_templates_active_success ON bank_templates(is_active, success_rate) 
    WHERE is_active = true AND success_rate IS NOT NULL;
```

---

## 📋 Структура template_data

### Полная структура JSONB:

```json
{
    "version": 1,
    "created_at": "2025-01-15T10:00:00Z",
    "updated_at": "2025-01-15T10:00:00Z",
    
    "layout": {
        "regions": [
            {
                "name": "header",
                "bbox": {"x": 0, "y": 0, "width": 595, "height": 100},
                "contains": ["bank_name", "logo", "address"],
                "priority": "high"
            },
            {
                "name": "amount_section",
                "bbox": {"x": 300, "y": 200, "width": 200, "height": 50},
                "contains": ["amount", "currency"],
                "priority": "critical"
            },
            {
                "name": "recipient_section",
                "bbox": {"x": 50, "y": 150, "width": 300, "height": 100},
                "contains": ["recipient_name", "recipient_account"],
                "priority": "important"
            },
            {
                "name": "sender_section",
                "bbox": {"x": 50, "y": 250, "width": 300, "height": 100},
                "contains": ["sender_name", "sender_card"],
                "priority": "important"
            },
            {
                "name": "date_time_section",
                "bbox": {"x": 400, "y": 300, "width": 150, "height": 50},
                "contains": ["date", "time"],
                "priority": "critical"
            },
            {
                "name": "footer",
                "bbox": {"x": 0, "y": 700, "width": 595, "height": 50},
                "contains": ["transaction_id", "status"],
                "priority": "optional"
            }
        ],
        "page_size": {"width": 595, "height": 842},  // A4 в points
        "orientation": "portrait"
    },
    
    "patterns": {
        "bank_name": {
            "regex": [
                "СБЕРБАНК",
                "СБЕР БАНК",
                "SBERBANK"
            ],
            "case_sensitive": false,
            "priority": "high"
        },
        "amount": {
            "regex": [
                "\\d+[,\\.]\\d{2}\\s*₽",
                "\\d+[,\\.]\\d{2}\\s*RUB",
                "Сумма:\\s*\\d+[,\\.]\\d{2}"
            ],
            "format": "decimal",
            "decimal_separator": ",",
            "thousands_separator": " ",
            "currency_symbol": "₽",
            "priority": "critical"
        },
        "date": {
            "regex": [
                "\\d{2}\\.\\d{2}\\.\\d{4}",
                "\\d{4}-\\d{2}-\\d{2}",
                "\\d{2}/\\d{2}/\\d{4}"
            ],
            "format": "DD.MM.YYYY",
            "priority": "critical"
        },
        "time": {
            "regex": [
                "\\d{2}:\\d{2}:\\d{2}",
                "\\d{2}:\\d{2}"
            ],
            "format": "HH:mm:ss",
            "priority": "important"
        },
        "recipient": {
            "regex": [
                "Получатель:\\s*(.+?)\\n",
                "Бенефициар:\\s*(.+?)\\n"
            ],
            "priority": "important"
        },
        "sender": {
            "regex": [
                "Отправитель:\\s*(.+?)\\n",
                "Плательщик:\\s*(.+?)\\n"
            ],
            "priority": "important"
        },
        "transaction_id": {
            "regex": [
                "Транзакция:\\s*([A-Z0-9]+)",
                "ID:\\s*([A-Z0-9]+)"
            ],
            "priority": "optional"
        },
        "payment_status": {
            "regex": [
                "Успешно",
                "Одобрено",
                "Выполнено"
            ],
            "priority": "critical"
        }
    },
    
    "visual_features": {
        "colors": {
            "primary": "#1A9F29",  // Зеленый Сбербанка
            "secondary": "#FFFFFF",
            "text": "#000000"
        },
        "fonts": {
            "header": ["Arial", "Helvetica"],
            "body": ["Times New Roman", "Times"]
        },
        "logo": {
            "location": {"x": 50, "y": 20, "width": 100, "height": 50},
            "hash": "a1b2c3d4...",  // Хеш изображения логотипа
            "path": "storage/bank_templates/sberbank/logo.png"
        },
        "watermark": {
            "present": false,
            "pattern": null
        }
    },
    
    "extraction_rules": {
        "amount": {
            "method": "regex",
            "region": "amount_section",
            "pattern": "amount",
            "post_process": "parse_decimal"
        },
        "date": {
            "method": "regex",
            "region": "date_time_section",
            "pattern": "date",
            "post_process": "parse_date"
        },
        "recipient": {
            "method": "regex",
            "region": "recipient_section",
            "pattern": "recipient",
            "post_process": "clean_text"
        }
    },
    
    "validation_rules": {
        "amount_range": {
            "min": 0.01,
            "max": 999999999.99
        },
        "date_range": {
            "min_days_ago": 365,
            "max_days_ahead": 0
        },
        "required_fields": ["amount", "date", "recipient", "sender"]
    },
    
    "confidence_weights": {
        "layout_match": 0.3,
        "pattern_match": 0.4,
        "visual_match": 0.3
    }
}
```

---

## 📁 Хранение примеров

### Структура директорий:

```
storage/bank_templates/
└── {bank_name}/
    ├── template_v{version}.json       # Версия шаблона
    ├── logo.png                        # Логотип банка
    ├── samples/
    │   ├── sample_001.pdf
    │   ├── sample_001_page_001.png
    │   ├── sample_002.pdf
    │   └── sample_002_page_001.png
    └── learning/
        └── {document_id}/
            ├── image.png
            └── metadata.json
```

### Связь с БД:

**Поле `sample_images`:**
```json
[
    "storage/bank_templates/sberbank/samples/sample_001_page_001.png",
    "storage/bank_templates/sberbank/samples/sample_002_page_001.png"
]
```

**Поле `sample_pdfs`:**
```json
[
    "storage/bank_templates/sberbank/samples/sample_001.pdf",
    "storage/bank_templates/sberbank/samples/sample_002.pdf"
]
```

---

## 🔄 Процесс создания шаблона

### 1. Автоматическое создание из примеров

**Алгоритм:**

```python
# Псевдокод
def create_template_from_examples(bank_name, document_ids, min_examples=10):
    """
    Создает шаблон банка из примеров документов
    """
    if len(document_ids) < min_examples:
        raise ValueError(f"Need at least {min_examples} examples")
    
    # Загружаем документы
    documents = db.query(documents).filter(
        documents.id.in_(document_ids)
    ).all()
    
    # Анализируем общие паттерны
    layout_patterns = analyze_layout_patterns(documents)
    text_patterns = analyze_text_patterns(documents)
    visual_patterns = analyze_visual_patterns(documents)
    
    # Создаем шаблон
    template_data = {
        "version": 1,
        "layout": layout_patterns,
        "patterns": text_patterns,
        "visual_features": visual_patterns,
        "extraction_rules": create_extraction_rules(layout_patterns, text_patterns),
        "validation_rules": create_validation_rules(documents),
        "confidence_weights": {
            "layout_match": 0.3,
            "pattern_match": 0.4,
            "visual_match": 0.3
        }
    }
    
    # Сохраняем примеры
    sample_images = []
    sample_pdfs = []
    
    for doc in documents:
        sample_images.append(doc.image_path)
        sample_pdfs.append(doc.file_path)
    
    # Создаем запись в БД
    bank_template = bank_templates(
        bank_name=bank_name,
        template_data=template_data,
        sample_images=sample_images,
        sample_pdfs=sample_pdfs,
        sample_count=len(documents),
        examples_collected=len(documents),
        is_learning=False,
        created_by=get_current_user()
    )
    
    db.add(bank_template)
    db.commit()
    
    # Сохраняем файлы
    save_template_files(bank_name, template_data, documents)
    
    return bank_template
```

### 2. Анализ паттернов

**Анализ layout:**

```python
# Псевдокод
def analyze_layout_patterns(documents):
    """
    Анализирует общие паттерны расположения элементов
    """
    all_regions = []
    
    for doc in documents:
        # Извлекаем регионы из extracted_data
        regions = extract_regions_from_document(doc)
        all_regions.append(regions)
    
    # Находим общие регионы
    common_regions = find_common_regions(all_regions)
    
    return {
        "regions": common_regions,
        "page_size": get_common_page_size(documents),
        "orientation": get_common_orientation(documents)
    }
```

**Анализ текстовых паттернов:**

```python
# Псевдокод
def analyze_text_patterns(documents):
    """
    Анализирует текстовые паттерны (regex)
    """
    patterns = {}
    
    for field in ["amount", "date", "recipient", "sender"]:
        # Извлекаем значения поля из всех документов
        values = [doc.extracted_data.get(field, {}).get("value") for doc in documents]
        values = [v for v in values if v]
        
        # Создаем regex паттерны
        regex_patterns = generate_regex_patterns(values)
        
        patterns[field] = {
            "regex": regex_patterns,
            "priority": get_field_priority(field)
        }
    
    return patterns
```

---

## 🔍 Использование шаблонов для template matching

### Процесс определения банка:

**Алгоритм:**

```python
# Псевдокод
def match_bank_template(document):
    """
    Определяет банк документа по шаблонам
    """
    # Загружаем все активные шаблоны
    templates = db.query(bank_templates).filter(
        bank_templates.is_active == true
    ).all()
    
    best_match = None
    best_score = 0.0
    
    for template in templates:
        # Вычисляем score совпадения
        score = calculate_match_score(document, template)
        
        if score > best_score:
            best_score = score
            best_match = template
    
    # Обновляем статистику
    if best_match and best_score > 0.7:  # Порог совпадения
        best_match.usage_count += 1
        best_match.last_used_at = NOW()
        
        # Обновляем среднюю уверенность
        if best_match.match_confidence_avg is None:
            best_match.match_confidence_avg = best_score
        else:
            best_match.match_confidence_avg = (
                best_match.match_confidence_avg * 0.9 + best_score * 0.1
            )
        
        db.commit()
        
        return best_match, best_score
    
    return None, 0.0
```

### Расчет score совпадения:

```python
# Псевдокод
def calculate_match_score(document, template):
    """
    Вычисляет score совпадения документа с шаблоном
    """
    weights = template.template_data.get("confidence_weights", {
        "layout_match": 0.3,
        "pattern_match": 0.4,
        "visual_match": 0.3
    })
    
    # Layout match
    layout_score = match_layout(document, template.template_data["layout"])
    
    # Pattern match
    pattern_score = match_patterns(document, template.template_data["patterns"])
    
    # Visual match
    visual_score = match_visual(document, template.template_data["visual_features"])
    
    # Взвешенная сумма
    total_score = (
        layout_score * weights["layout_match"] +
        pattern_score * weights["pattern_match"] +
        visual_score * weights["visual_match"]
    )
    
    return total_score
```

---

## 🎓 Адаптация к новым банкам

### Процесс обучения на новых примерах:

**Алгоритм:**

```python
# Псевдокод
def adapt_to_new_bank(bank_name, document_ids):
    """
    Адаптирует систему к новому банку
    """
    # Проверяем, есть ли уже шаблон
    existing_template = db.query(bank_templates).filter(
        bank_templates.bank_name == bank_name
    ).first()
    
    if existing_template:
        # Обновляем существующий шаблон
        update_template_from_examples(existing_template, document_ids)
    else:
        # Создаем новый шаблон
        create_template_from_examples(bank_name, document_ids)
    
    # Помечаем как обучающийся
    template = db.query(bank_templates).filter(
        bank_templates.bank_name == bank_name
    ).first()
    
    template.is_learning = True
    template.learning_started_at = NOW()
    template.examples_collected = len(document_ids)
    
    db.commit()
    
    return template
```

### Few-shot learning:

**Требования:**
- Минимум 10-20 примеров (настраиваемо через `ai_settings`)
- Автоматическое создание шаблона при накоплении примеров
- Использование transfer learning от похожих банков

---

## 📊 Статистика и мониторинг

### Метрики шаблонов:

**1. Использование:**
- `usage_count` - количество использований
- `last_used_at` - последнее использование
- `success_rate` - процент успешных определений

**2. Качество:**
- `match_confidence_avg` - средняя уверенность совпадения
- Количество ложных срабатываний
- Количество пропущенных совпадений

**3. Обучение:**
- `examples_collected` - собрано примеров
- `examples_required` - требуется примеров
- `is_learning` - в процессе обучения

### API для управления:

```
GET /api/v1/bank-templates
GET /api/v1/bank-templates/{bank_name}
POST /api/v1/bank-templates
PUT /api/v1/bank-templates/{bank_name}
DELETE /api/v1/bank-templates/{bank_name}
GET /api/v1/bank-templates/{bank_name}/stats
POST /api/v1/bank-templates/{bank_name}/learn
```

---

## 🔄 Версионирование шаблонов

### Стратегия:

**1. Версионирование:**
- При значительных изменениях создается новая версия
- Старые версии сохраняются для отката
- Текущая версия указывается через `template_version`

**2. Миграция:**
- Автоматическое обновление шаблонов при улучшении
- Сохранение истории изменений

---

## ✅ Резюме

### Структура хранения:

1. ✅ **Таблица БД** - `bank_templates` с полной схемой
2. ✅ **Шаблон** - JSONB с layout, patterns, visual_features
3. ✅ **Примеры** - пути к sample_images и sample_pdfs
4. ✅ **Статистика** - usage_count, success_rate, match_confidence_avg

### Процессы:

1. ✅ **Создание** - автоматическое из примеров
2. ✅ **Template matching** - определение банка по шаблону
3. ✅ **Адаптация** - few-shot learning для новых банков
4. ✅ **Обновление** - улучшение шаблонов на новых данных
5. ✅ **Версионирование** - управление версиями шаблонов

---

**Архитектура хранения банковских шаблонов готова к реализации!**

