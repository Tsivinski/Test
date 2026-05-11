# DATABASE_SCHEMA.md - Полная схема базы данных

**Дата:** 2025-12-14  
**Статус:** Детальное проектирование

---

## 🎯 Цель документа

Определить полную схему базы данных системы PDF Check Auth: все таблицы, поля, типы данных, индексы, связи, ограничения и значения по умолчанию.

---

## 📋 Общие принципы

### Типы данных:
- **SERIAL/BIGSERIAL** - для автоинкрементных ID
- **VARCHAR(n)** - для строк фиксированной/переменной длины
- **TEXT** - для длинных строк
- **INTEGER/BIGINT** - для чисел
- **BOOLEAN** - для булевых значений
- **TIMESTAMP** - для дат и времени (UTC)
- **JSONB** - для структурированных данных (настройки, результаты анализа)
- **NUMERIC/DECIMAL** - для денежных сумм и процентов

### Ограничения:
- **NOT NULL** - обязательное поле
- **UNIQUE** - уникальное значение
- **DEFAULT** - значение по умолчанию
- **CHECK** - проверка значений
- **FOREIGN KEY** - внешние ключи с CASCADE/SET NULL

### Индексы:
- **PRIMARY KEY** - первичный ключ (автоматически создает индекс)
- **UNIQUE INDEX** - для уникальных полей
- **BTREE INDEX** - для обычных полей (по умолчанию)
- **GIN INDEX** - для JSONB полей (для быстрого поиска)
- **COMPOSITE INDEX** - для комбинаций полей

### Именование:
- Таблицы: `snake_case`, множественное число (`users`, `documents`)
- Поля: `snake_case` (`user_id`, `created_at`)
- Индексы: `idx_<table>_<field>` или `idx_<table>_<field1>_<field2>`

---

## 📊 Список таблиц

1. **users** - Пользователи системы (веб + Telegram)
2. **companies** - Компании/организации
3. **documents** - Документы (PDF чеки) и результаты анализа
4. **document_labels** - Разметка документов для обучения
5. **model_versions** - Версии ML моделей
6. **training_data** - Данные для обучения моделей
7. **ai_settings** - Настройки AI системы
8. **ai_settings_history** - История изменений настроек AI
9. **rate_limiting_settings** - Настройки rate limiting
10. **batch_processing_settings** - Настройки batch processing
11. **system_settings** - Общие настройки системы
12. **system_settings_history** - История изменений системных настроек
13. **batch_jobs** - Задачи массовой обработки
14. **bank_templates** - Шаблоны банков
15. **api_keys** - API ключи пользователей
16. **refresh_tokens** - Refresh токены для JWT
17. **notifications** - Уведомления пользователей
18. **export_jobs** - Задачи экспорта данных
19. **file_storage** - Дедупликация файлов (опционально)
20. **user_sessions** - Активные сессии пользователей (опционально)
21. **audit_logs** - Audit логи (важные события)
22. **system_logs** - Системные логи (опционально, рекомендуется файлы/Loki)

---

## 1. Таблица `users`

**Назначение:** Хранение информации о пользователях системы (веб и Telegram)

### Схема:

```sql
CREATE TABLE users (
    -- Основные поля
    id SERIAL PRIMARY KEY,
    
    -- Веб-аккаунт (может быть NULL если регистрация только через бот)
    email VARCHAR(255) UNIQUE,
    password_hash VARCHAR(255),  -- Argon2id/bcrypt hash
    email_verified BOOLEAN DEFAULT false,
    email_verification_token VARCHAR(255),
    email_verification_expires_at TIMESTAMP,
    
    -- Telegram аккаунт (может быть NULL если регистрация только через веб)
    telegram_id BIGINT UNIQUE,
    telegram_username VARCHAR(255),
    telegram_first_name VARCHAR(255),
    telegram_last_name VARCHAR(255),
    
    -- Общие данные
    first_name VARCHAR(255),
    last_name VARCHAR(255),
    phone VARCHAR(50),
    
    -- Связи
    company_id INTEGER NOT NULL REFERENCES companies(id) ON DELETE RESTRICT,
    
    -- Роли и права
    role VARCHAR(20) NOT NULL DEFAULT 'user' CHECK (role IN ('user', 'vip', 'admin')),
    is_active BOOLEAN DEFAULT true,
    is_blocked BOOLEAN DEFAULT false,
    blocked_reason TEXT,
    blocked_at TIMESTAMP,
    blocked_by INTEGER REFERENCES users(id),
    
    -- Настройки уведомлений
    notification_settings JSONB DEFAULT '{
        "email_notifications": true,
        "telegram_notifications": true,
        "web_notifications": true,
        "notification_types": {
            "document_processed": true,
            "document_failed": true,
            "batch_completed": true,
            "system_alerts": false
        }
    }'::jsonb,
    
    -- Метаданные
    created_at TIMESTAMP NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMP NOT NULL DEFAULT NOW(),
    last_login_at TIMESTAMP,
    last_login_ip VARCHAR(45),  -- IPv6 support
    login_count INTEGER DEFAULT 0,
    
    -- Ограничения
    CONSTRAINT users_email_or_telegram_check CHECK (
        email IS NOT NULL OR telegram_id IS NOT NULL
    )
);

-- Индексы
CREATE INDEX idx_users_email ON users(email) WHERE email IS NOT NULL;
CREATE INDEX idx_users_telegram_id ON users(telegram_id) WHERE telegram_id IS NOT NULL;
CREATE INDEX idx_users_company_id ON users(company_id);
CREATE INDEX idx_users_role ON users(role);
CREATE INDEX idx_users_is_active ON users(is_active);
CREATE INDEX idx_users_created_at ON users(created_at);

-- Композитные индексы
CREATE INDEX idx_users_company_role ON users(company_id, role);
CREATE INDEX idx_users_active_role ON users(is_active, role) WHERE is_active = true;
```

### Описание полей:

**Основные:**
- `id` - Уникальный идентификатор пользователя
- `email` - Email для веб-аккаунта (может быть NULL)
- `password_hash` - Хеш пароля (Argon2id/bcrypt)
- `telegram_id` - Telegram User ID (может быть NULL)

**Верификация:**
- `email_verified` - Подтвержден ли email
- `email_verification_token` - Токен для подтверждения email
- `email_verification_expires_at` - Срок действия токена

**Роли:**
- `role` - Роль пользователя: 'user' (по умолчанию), 'vip', 'admin'
- `is_active` - Активен ли аккаунт
- `is_blocked` - Заблокирован ли аккаунт
- `blocked_reason` - Причина блокировки
- `blocked_at` - Дата блокировки
- `blocked_by` - Кто заблокировал (admin)

**Настройки:**
- `notification_settings` - Настройки уведомлений в JSONB

**Метаданные:**
- `created_at` - Дата создания
- `updated_at` - Дата последнего обновления (автоматически обновляется)
- `last_login_at` - Дата последнего входа
- `last_login_ip` - IP последнего входа
- `login_count` - Количество входов

### Ограничения:

1. **CHECK constraint:** Должен быть либо `email`, либо `telegram_id` (или оба)
2. **UNIQUE:** `email` и `telegram_id` уникальны
3. **FOREIGN KEY:** `company_id` ссылается на `companies(id)`
4. **FOREIGN KEY:** `blocked_by` ссылается на `users(id)`

### Триггеры:

```sql
-- Автоматическое обновление updated_at
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = NOW();
    RETURN NEW;
END;
$$ language 'plpgsql';

CREATE TRIGGER update_users_updated_at BEFORE UPDATE ON users
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
```

---

## 2. Таблица `companies`

**Назначение:** Хранение информации о компаниях/организациях

### Схема:

```sql
CREATE TABLE companies (
    id SERIAL PRIMARY KEY,
    
    -- Основная информация
    name VARCHAR(255) NOT NULL UNIQUE,
    description TEXT,
    
    -- Контактная информация
    contact_email VARCHAR(255),
    contact_phone VARCHAR(50),
    website VARCHAR(255),
    
    -- Адрес
    address TEXT,
    city VARCHAR(100),
    country VARCHAR(100),
    
    -- Идентификаторы
    inn VARCHAR(20),  -- ИНН компании
    ogrn VARCHAR(20),  -- ОГРН компании
    
    -- Настройки компании
    settings JSONB DEFAULT '{
        "max_documents": null,
        "max_users": null,
        "features": {
            "batch_processing": false,
            "api_access": false
        }
    }'::jsonb,
    
    -- Метаданные
    created_at TIMESTAMP NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMP NOT NULL DEFAULT NOW(),
    is_active BOOLEAN DEFAULT true,
    
    -- Создатель компании
    created_by INTEGER REFERENCES users(id)
);

-- Индексы
CREATE INDEX idx_companies_name ON companies(name);
CREATE INDEX idx_companies_inn ON companies(inn) WHERE inn IS NOT NULL;
CREATE INDEX idx_companies_is_active ON companies(is_active);
CREATE INDEX idx_companies_created_at ON companies(created_at);

-- Триггер для updated_at
CREATE TRIGGER update_companies_updated_at BEFORE UPDATE ON companies
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
```

### Описание полей:

- `name` - Название компании (уникальное)
- `description` - Описание компании
- `inn` - ИНН компании (опционально)
- `ogrn` - ОГРН компании (опционально)
- `settings` - Настройки компании в JSONB (лимиты, функции)

---

## 3. Таблица `documents`

**Назначение:** Хранение информации о загруженных документах и результатах их анализа

### Схема:

```sql
CREATE TABLE documents (
    id SERIAL PRIMARY KEY,
    
    -- Идентификаторы
    document_id VARCHAR(50) UNIQUE NOT NULL,  -- Публичный ID (doc_12345)
    
    -- Связи
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    company_id INTEGER NOT NULL REFERENCES companies(id) ON DELETE RESTRICT,
    
    -- Файл
    filename VARCHAR(255) NOT NULL,
    original_filename VARCHAR(255) NOT NULL,
    file_path TEXT NOT NULL,  -- Путь к файлу в storage/
    file_size BIGINT NOT NULL,  -- Размер в байтах
    file_hash VARCHAR(64),  -- SHA-256 хеш файла для дедупликации
    mime_type VARCHAR(100) DEFAULT 'application/pdf',
    
    -- Статус обработки
    status VARCHAR(20) NOT NULL DEFAULT 'pending' CHECK (
        status IN ('pending', 'processing', 'completed', 'failed', 'cancelled')
    ),
    processing_started_at TIMESTAMP,
    processing_completed_at TIMESTAMP,
    processing_time_ms INTEGER,  -- Время обработки в миллисекундах
    error_message TEXT,
    error_details JSONB,
    
    -- Результаты анализа (основные поля для быстрого поиска)
    authenticity_status VARCHAR(20) CHECK (
        authenticity_status IN ('authentic', 'suspicious', 'fake', 'unknown')
    ),
    authenticity_score NUMERIC(5, 4),  -- 0.0000 - 1.0000
    authenticity_confidence NUMERIC(5, 4),  -- 0.0000 - 1.0000
    authenticity_details JSONB,  -- Полный объект authenticity (status, score, breakdown, explanation)
    
    -- Извлеченные данные (основные поля для поиска)
    extracted_amount NUMERIC(15, 2),
    extracted_currency VARCHAR(10) DEFAULT 'RUB',
    extracted_date DATE,
    extracted_time TIME,
    extracted_bank VARCHAR(100),
    extracted_recipient VARCHAR(255),
    extracted_sender VARCHAR(255),
    extracted_payment_status VARCHAR(50),
    extracted_transaction_id VARCHAR(100),
    
    -- Полные результаты анализа (JSONB)
    metadata_analysis JSONB,  -- Результаты анализа метаданных PDF
    visual_analysis JSONB,  -- Результаты визуального анализа
    extracted_data JSONB,  -- Полные извлеченные данные с статусами
    extraction_summary JSONB,  -- Сводка по извлечению полей
    explainability_data JSONB,  -- Данные для объяснимости (SHAP, LIME)
    learning_feedback JSONB,  -- Данные для обучения
    
    -- OCR результаты
    ocr_results JSONB,  -- Результаты от разных OCR движков
    ocr_text TEXT,  -- Извлеченный текст (для полнотекстового поиска)
    ocr_confidence NUMERIC(5, 4),
    ocr_engine_used VARCHAR(50),
    
    -- Пути к файлам
    image_path TEXT,  -- Путь к изображению чека
    heatmap_path TEXT,  -- Путь к heatmap аномалий
    attention_map_path TEXT,  -- Путь к attention map
    
    -- Источник загрузки
    upload_source VARCHAR(20) CHECK (upload_source IN ('web', 'telegram', 'api', 'batch')),
    batch_job_id INTEGER REFERENCES batch_jobs(id),
    
    -- Метаданные
    created_at TIMESTAMP NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMP NOT NULL DEFAULT NOW(),
    
    -- Ограничения
    CONSTRAINT documents_authenticity_check CHECK (
        (authenticity_status IS NULL AND authenticity_score IS NULL AND authenticity_details IS NULL) OR
        (authenticity_status IS NOT NULL AND authenticity_score IS NOT NULL)
    )
    -- Примечание: Проверка согласованности company_id выполняется через триггер check_document_company_consistency_trigger
    -- (PostgreSQL не поддерживает подзапросы в CHECK constraints)
);

-- Индексы
CREATE INDEX idx_documents_document_id ON documents(document_id);
CREATE INDEX idx_documents_user_id ON documents(user_id);
CREATE INDEX idx_documents_company_id ON documents(company_id);
CREATE INDEX idx_documents_status ON documents(status);
CREATE INDEX idx_documents_authenticity_status ON documents(authenticity_status);
CREATE INDEX idx_documents_authenticity_score ON documents(authenticity_score);
CREATE INDEX idx_documents_extracted_date ON documents(extracted_date);
CREATE INDEX idx_documents_extracted_bank ON documents(extracted_bank);
CREATE INDEX idx_documents_created_at ON documents(created_at);
CREATE INDEX idx_documents_file_hash ON documents(file_hash) WHERE file_hash IS NOT NULL;

-- GIN индексы для JSONB полей (для быстрого поиска внутри JSON)
CREATE INDEX idx_documents_metadata_analysis_gin ON documents USING GIN(metadata_analysis);
CREATE INDEX idx_documents_extracted_data_gin ON documents USING GIN(extracted_data);
CREATE INDEX idx_documents_authenticity_details_gin ON documents USING GIN(authenticity_details);
CREATE INDEX idx_documents_ocr_results_gin ON documents USING GIN(ocr_results);

-- Полнотекстовый поиск по OCR тексту
CREATE INDEX idx_documents_ocr_text_fts ON documents USING GIN(to_tsvector('russian', ocr_text));

-- Композитные индексы
CREATE INDEX idx_documents_user_status ON documents(user_id, status);
CREATE INDEX idx_documents_company_status ON documents(company_id, status);
CREATE INDEX idx_documents_company_authenticity ON documents(company_id, authenticity_status);
CREATE INDEX idx_documents_date_status ON documents(extracted_date, status) WHERE extracted_date IS NOT NULL;

-- Триггер для updated_at
CREATE TRIGGER update_documents_updated_at BEFORE UPDATE ON documents
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();

-- Триггер для проверки согласованности company_id
CREATE OR REPLACE FUNCTION check_document_company_consistency()
RETURNS TRIGGER AS $$
BEGIN
    -- Проверяем, что company_id документа совпадает с company_id пользователя
    IF NEW.company_id != (SELECT company_id FROM users WHERE id = NEW.user_id) THEN
        RAISE EXCEPTION 'Document company_id (%) must match user company_id (%)', 
            NEW.company_id, 
            (SELECT company_id FROM users WHERE id = NEW.user_id);
    END IF;
    RETURN NEW;
END;
$$ language 'plpgsql';

CREATE TRIGGER check_document_company_consistency_trigger
    BEFORE INSERT OR UPDATE ON documents
    FOR EACH ROW EXECUTE FUNCTION check_document_company_consistency();
```

### Описание полей:

**Основные:**
- `document_id` - Публичный ID документа (doc_12345)
- `user_id` - Владелец документа
- `company_id` - Компания документа

**Файл:**
- `filename` - Имя файла в системе
- `original_filename` - Оригинальное имя файла
- `file_path` - Путь к файлу в storage/
- `file_size` - Размер файла в байтах
- `file_hash` - SHA-256 хеш для дедупликации

**Статус:**
- `status` - Статус обработки (pending, processing, completed, failed)
- `processing_time_ms` - Время обработки

**Результаты (основные поля):**
- `authenticity_status` - Статус подлинности
- `authenticity_score` - Оценка подлинности (0.0-1.0)
- `extracted_amount` - Извлеченная сумма
- `extracted_date` - Извлеченная дата
- `extracted_bank` - Извлеченный банк

**Результаты (JSONB):**
- `metadata_analysis` - Полный анализ метаданных
- `visual_analysis` - Полный визуальный анализ
- `extracted_data` - Полные извлеченные данные
- `explainability_data` - Данные для объяснимости

**OCR:**
- `ocr_text` - Извлеченный текст (для поиска)
- `ocr_results` - Результаты от всех OCR движков

---

## 4. Таблица `document_labels`

**Назначение:** Разметка документов для обучения моделей

### Схема:

```sql
CREATE TABLE document_labels (
    id SERIAL PRIMARY KEY,
    
    -- Связи
    document_id INTEGER NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
    user_id INTEGER NOT NULL REFERENCES users(id),  -- Кто разметил
    
    -- Разметка
    label VARCHAR(20) NOT NULL CHECK (label IN ('original', 'fake', 'unknown')),
    confidence INTEGER CHECK (confidence >= 0 AND confidence <= 100),  -- Уверенность разметчика (0-100)
    
    -- Исправленные данные (если есть ошибки в извлечении)
    corrected_data JSONB,  -- Исправленные значения полей
    
    -- Комментарий
    feedback TEXT,
    notes TEXT,
    
    -- Метаданные
    created_at TIMESTAMP NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMP NOT NULL DEFAULT NOW(),
    
    -- Ограничение: один документ может быть размечен несколько раз (история)
    -- Но только последняя разметка считается актуальной
    is_current BOOLEAN DEFAULT true
);

-- Индексы
CREATE INDEX idx_document_labels_document_id ON document_labels(document_id);
CREATE INDEX idx_document_labels_user_id ON document_labels(user_id);
CREATE INDEX idx_document_labels_label ON document_labels(label);
CREATE INDEX idx_document_labels_is_current ON document_labels(is_current) WHERE is_current = true;
CREATE INDEX idx_document_labels_created_at ON document_labels(created_at);

-- Композитный индекс
CREATE INDEX idx_document_labels_document_current ON document_labels(document_id, is_current) WHERE is_current = true;

-- Триггер для updated_at
CREATE TRIGGER update_document_labels_updated_at BEFORE UPDATE ON document_labels
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
```

### Описание полей:

- `label` - Метка: 'original' (подлинный), 'fake' (поддельный), 'unknown' (неизвестно)
- `corrected_data` - Исправленные данные в JSONB формате
- `is_current` - Актуальная ли разметка (может быть несколько версий разметки)

---

## 5. Таблица `model_versions`

**Назначение:** Версионирование ML моделей

### Схема:

```sql
CREATE TABLE model_versions (
    id SERIAL PRIMARY KEY,
    
    -- Идентификация модели
    model_name VARCHAR(100) NOT NULL,  -- vision_ai, extraction, authenticity, ensemble
    version VARCHAR(50) NOT NULL,  -- v1.2.0, semantic versioning
    model_type VARCHAR(50) NOT NULL,  -- pytorch, onnx, torchscript
    
    -- Файлы модели
    model_path TEXT NOT NULL,  -- Путь к файлу модели
    model_size_bytes BIGINT,  -- Размер файла модели
    model_hash VARCHAR(64),  -- SHA-256 хеш файла
    
    -- Метаданные модели
    metadata JSONB DEFAULT '{
        "architecture": {},
        "training_config": {},
        "hyperparameters": {},
        "dataset_info": {},
        "training_time": null,
        "training_samples": 0
    }'::jsonb,
    
    -- Метрики качества
    accuracy NUMERIC(5, 4),
    precision NUMERIC(5, 4),
    recall NUMERIC(5, 4),
    f1_score NUMERIC(5, 4),
    validation_accuracy NUMERIC(5, 4),
    test_accuracy NUMERIC(5, 4),
    
    -- Статус
    status VARCHAR(20) NOT NULL DEFAULT 'training' CHECK (
        status IN ('training', 'testing', 'active', 'deprecated', 'archived')
    ),
    is_production BOOLEAN DEFAULT false,  -- Используется ли в production
    is_active BOOLEAN DEFAULT false,  -- Активна ли версия (для симлинка current)
    
    -- A/B тестирование
    ab_test_enabled BOOLEAN DEFAULT false,
    ab_test_started_at TIMESTAMP,
    ab_test_ends_at TIMESTAMP,
    ab_test_traffic_percentage INTEGER CHECK (ab_test_traffic_percentage >= 0 AND ab_test_traffic_percentage <= 100),
    
    -- Связи
    trained_by INTEGER REFERENCES users(id),
    parent_version_id INTEGER REFERENCES model_versions(id),  -- Версия на основе которой обучена
    
    -- Метаданные
    created_at TIMESTAMP NOT NULL DEFAULT NOW(),
    activated_at TIMESTAMP,  -- Когда активирована в production
    deprecated_at TIMESTAMP
);

-- Индексы
CREATE INDEX idx_model_versions_model_name ON model_versions(model_name);
CREATE INDEX idx_model_versions_version ON model_versions(version);
CREATE INDEX idx_model_versions_status ON model_versions(status);
CREATE INDEX idx_model_versions_is_production ON model_versions(is_production) WHERE is_production = true;
CREATE INDEX idx_model_versions_is_active ON model_versions(is_active) WHERE is_active = true;
CREATE INDEX idx_model_versions_created_at ON model_versions(created_at);

-- Композитные индексы
CREATE INDEX idx_model_versions_name_version ON model_versions(model_name, version);
CREATE UNIQUE INDEX idx_model_versions_name_version_unique ON model_versions(model_name, version);
CREATE INDEX idx_model_versions_name_status ON model_versions(model_name, status);
CREATE INDEX idx_model_versions_name_active ON model_versions(model_name, is_active) WHERE is_active = true;
```

### Описание полей:

- `model_name` - Имя модели (vision_ai, extraction, authenticity, ensemble)
- `version` - Версия модели (semantic versioning: v1.2.0)
- `model_path` - Путь к файлу модели (storage/models/{model_name}/{version}/)
- `metadata` - Метаданные модели в JSONB (архитектура, обучение, зависимости)
- `is_production` - Используется ли в production
- `is_active` - Активна ли версия (для симлинка current)
- `ab_test_enabled` - Включено ли A/B тестирование

---

## 6. Таблица `training_data`

**Назначение:** Данные для обучения моделей

### Схема:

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
CREATE INDEX idx_training_data_label_verified ON training_data(label, is_verified) WHERE is_verified = true;
CREATE INDEX idx_training_data_label_quality ON training_data(label, quality_score) WHERE quality_score >= 0.7;
CREATE INDEX idx_training_data_unused_quality ON training_data(quality_score, used_in_training) 
    WHERE used_in_training = false AND quality_score >= 0.8;

-- Триггер для updated_at
CREATE TRIGGER update_training_data_updated_at BEFORE UPDATE ON training_data
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
```

### Описание полей:

- `features` - Извлеченные признаки в JSONB
- `image_path` - Путь к изображению для обучения
- `label` - Метка для обучения
- `quality_score` - Оценка качества данных
- `used_in_training` - Использовались ли в обучении

---

## 7. Таблица `ai_settings`

**Назначение:** Настройки AI системы (обучение, извлечение данных, визуальный анализ и т.д.)

### Схема:

```sql
CREATE TABLE ai_settings (
    id SERIAL PRIMARY KEY,
    
    -- Категория настроек
    category VARCHAR(50) NOT NULL,  -- training, extraction, vision_ai, metadata, ocr, authenticity, new_bank
    
    -- Настройки (JSONB)
    settings JSONB NOT NULL,
    
    -- Метаданные
    created_at TIMESTAMP NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMP NOT NULL DEFAULT NOW(),
    updated_by INTEGER REFERENCES users(id),
    
    -- Версионирование настроек
    version INTEGER DEFAULT 1,
    is_active BOOLEAN DEFAULT true,
    
    -- Ограничение: одна активная версия настроек для каждой категории
    CONSTRAINT ai_settings_category_active_unique UNIQUE (category, is_active) 
        DEFERRABLE INITIALLY DEFERRED
);

-- Индексы
CREATE INDEX idx_ai_settings_category ON ai_settings(category);
CREATE INDEX idx_ai_settings_is_active ON ai_settings(is_active) WHERE is_active = true;
CREATE INDEX idx_ai_settings_updated_at ON ai_settings(updated_at);

-- GIN индекс для settings
CREATE INDEX idx_ai_settings_settings_gin ON ai_settings USING GIN(settings);

-- Композитный индекс
CREATE INDEX idx_ai_settings_category_active ON ai_settings(category, is_active) WHERE is_active = true;

-- Триггер для updated_at
CREATE TRIGGER update_ai_settings_updated_at BEFORE UPDATE ON ai_settings
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
```

### Структура settings по категориям:

**training:**
```json
{
    "min_examples_for_retrain": 10,
    "auto_retrain_enabled": true,
    "retrain_schedule": "on_demand",
    "concept_drift_threshold": 0.1,
    "ab_testing_duration_days": 7
}
```

**extraction:**
```json
{
    "min_confidence_threshold": 0.7,
    "use_template_matching": true,
    "use_ner_model": true,
    "use_regex_patterns": true,
    "require_critical_fields": true
}
```

**vision_ai:**
```json
{
    "anomaly_detection_enabled": true,
    "anomaly_threshold": 0.5,
    "manipulation_detection_enabled": true,
    "image_preprocessing": {
        "enhance_contrast": true,
        "denoise": true,
        "deskew": true
    }
}
```

**authenticity:**
```json
{
    "weights": {
        "metadata": 0.4,
        "visual": 0.6
    },
    "thresholds": {
        "original": 0.85,
        "suspicious": 0.60,
        "fake": 0.40
    }
}
```

---

## 8. Таблица `rate_limiting_settings`

**Назначение:** Настройки rate limiting для разных ролей и операций

### Схема:

```sql
CREATE TABLE rate_limiting_settings (
    id SERIAL PRIMARY KEY,
    
    -- Роль и операция
    role VARCHAR(20) NOT NULL CHECK (role IN ('user', 'vip', 'admin')),
    operation VARCHAR(50) NOT NULL,  -- document_upload, api_calls, websocket_connections, batch_upload
    
    -- Лимиты
    limit_value INTEGER NOT NULL CHECK (limit_value > 0),
    window_seconds INTEGER NOT NULL CHECK (window_seconds > 0),  -- Окно времени в секундах
    
    -- Метаданные
    updated_at TIMESTAMP NOT NULL DEFAULT NOW(),
    updated_by INTEGER REFERENCES users(id),
    
    -- Ограничение: уникальная комбинация роли и операции
    CONSTRAINT rate_limiting_settings_role_operation_unique UNIQUE (role, operation)
);

-- Индексы
CREATE INDEX idx_rate_limiting_settings_role ON rate_limiting_settings(role);
CREATE INDEX idx_rate_limiting_settings_operation ON rate_limiting_settings(operation);
CREATE INDEX idx_rate_limiting_settings_role_operation ON rate_limiting_settings(role, operation);

-- Триггер для updated_at
CREATE TRIGGER update_rate_limiting_settings_updated_at BEFORE UPDATE ON rate_limiting_settings
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
```

### Примеры данных:

```sql
-- User: 20 документов/час
INSERT INTO rate_limiting_settings (role, operation, limit_value, window_seconds) 
VALUES ('user', 'document_upload', 20, 3600);

-- VIP: 100 документов/час
INSERT INTO rate_limiting_settings (role, operation, limit_value, window_seconds) 
VALUES ('vip', 'document_upload', 100, 3600);

-- Admin: 500 документов/час
INSERT INTO rate_limiting_settings (role, operation, limit_value, window_seconds) 
VALUES ('admin', 'document_upload', 500, 3600);
```

---

## 9. Таблица `batch_processing_settings`

**Назначение:** Настройки batch processing

### Схема:

```sql
CREATE TABLE batch_processing_settings (
    id SERIAL PRIMARY KEY,
    
    -- Основные настройки
    enabled BOOLEAN DEFAULT true,
    allowed_roles JSONB NOT NULL DEFAULT '["vip", "admin"]'::jsonb,  -- Роли с доступом
    
    -- Лимиты
    max_files_per_batch INTEGER DEFAULT 50 CHECK (max_files_per_batch > 0),
    max_batch_size_mb INTEGER DEFAULT 500 CHECK (max_batch_size_mb > 0),
    
    -- Rate limits для batch
    rate_limits JSONB NOT NULL DEFAULT '{
        "vip": {"requests_per_hour": 5},
        "admin": {"requests_per_hour": 20}
    }'::jsonb,
    
    -- Сообщение для обычных пользователей
    user_message JSONB NOT NULL DEFAULT '{
        "title": "Массовая загрузка недоступна",
        "message": "Массовая загрузка документов доступна только для VIP пользователей",
        "upgrade_info": "Для доступа к массовой загрузке необходимо получить VIP статус",
        "contact": "support@example.com"
    }'::jsonb,
    
    -- Приоритет обработки
    default_priority VARCHAR(20) DEFAULT 'low' CHECK (default_priority IN ('high', 'normal', 'low')),
    
    -- Метаданные
    updated_at TIMESTAMP NOT NULL DEFAULT NOW(),
    updated_by INTEGER REFERENCES users(id),
    
    -- Ограничение: только одна активная запись настроек
    CONSTRAINT batch_processing_settings_single_row CHECK (id = 1)
);

-- Индексы
CREATE INDEX idx_batch_processing_settings_enabled ON batch_processing_settings(enabled);

-- GIN индексы
CREATE INDEX idx_batch_processing_settings_allowed_roles_gin ON batch_processing_settings USING GIN(allowed_roles);
CREATE INDEX idx_batch_processing_settings_rate_limits_gin ON batch_processing_settings USING GIN(rate_limits);

-- Триггер для updated_at
CREATE TRIGGER update_batch_processing_settings_updated_at BEFORE UPDATE ON batch_processing_settings
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
```

### Описание:

- Только одна запись настроек (id = 1)
- `allowed_roles` - JSONB массив ролей с доступом
- `rate_limits` - JSONB с лимитами для каждой роли
- `user_message` - Сообщение для обычных пользователей

---

## 10. Таблица `system_settings`

**Назначение:** Общие настройки системы

### Схема:

```sql
CREATE TABLE system_settings (
    id SERIAL PRIMARY KEY,
    
    -- Ключ настройки
    setting_key VARCHAR(100) NOT NULL UNIQUE,
    
    -- Значение настройки
    setting_value JSONB NOT NULL,
    
    -- Тип настройки
    setting_type VARCHAR(50) NOT NULL,  -- string, integer, boolean, json, etc.
    
    -- Описание
    description TEXT,
    
    -- Категория
    category VARCHAR(50),  -- security, performance, features, etc.
    
    -- Метаданные
    updated_at TIMESTAMP NOT NULL DEFAULT NOW(),
    updated_by INTEGER REFERENCES users(id),
    
    -- Версионирование
    version INTEGER DEFAULT 1
);

-- Индексы
CREATE INDEX idx_system_settings_key ON system_settings(setting_key);
CREATE INDEX idx_system_settings_category ON system_settings(category);
CREATE INDEX idx_system_settings_updated_at ON system_settings(updated_at);

-- GIN индекс
CREATE INDEX idx_system_settings_value_gin ON system_settings USING GIN(setting_value);

-- Триггер для updated_at
CREATE TRIGGER update_system_settings_updated_at BEFORE UPDATE ON system_settings
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
```

### Примеры настроек:

```sql
-- Политика паролей
INSERT INTO system_settings (setting_key, setting_value, setting_type, category, description) 
VALUES (
    'password_policy',
    '{
        "min_length": 4,
        "max_length": 128,
        "require_uppercase": false,
        "require_lowercase": false,
        "require_digits": false,
        "require_special": false,
        "check_breaches": false
    }'::jsonb,
    'json',
    'security',
    'Политика паролей'
);

-- Максимальный размер файла
INSERT INTO system_settings (setting_key, setting_value, setting_type, category, description) 
VALUES (
    'max_file_size_mb',
    '50'::jsonb,
    'integer',
    'performance',
    'Максимальный размер файла в MB'
);
```

---

## 11. Таблица `batch_jobs`

**Назначение:** Задачи массовой обработки документов

### Схема:

```sql
CREATE TABLE batch_jobs (
    id SERIAL PRIMARY KEY,
    
    -- Идентификатор
    batch_id VARCHAR(50) UNIQUE NOT NULL,  -- batch_12345
    
    -- Связи
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    company_id INTEGER NOT NULL REFERENCES companies(id) ON DELETE RESTRICT,
    
    -- Статус
    status VARCHAR(20) NOT NULL DEFAULT 'queued' CHECK (
        status IN ('queued', 'processing', 'completed', 'failed', 'cancelled')
    ),
    
    -- Прогресс
    total_files INTEGER NOT NULL DEFAULT 0,
    processed_files INTEGER DEFAULT 0,
    completed_files INTEGER DEFAULT 0,
    failed_files INTEGER DEFAULT 0,
    progress NUMERIC(5, 4) DEFAULT 0.0,  -- 0.0 - 1.0
    
    -- Файлы
    file_list JSONB NOT NULL,  -- Список файлов с путями
    accepted_files INTEGER DEFAULT 0,
    rejected_files INTEGER DEFAULT 0,
    rejection_reasons JSONB,  -- Причины отклонения файлов
    
    -- Результаты
    results JSONB,  -- Результаты обработки каждого файла
    
    -- Время
    started_at TIMESTAMP,
    completed_at TIMESTAMP,
    estimated_time_seconds INTEGER,
    actual_time_seconds INTEGER,
    
    -- Ошибки
    error_message TEXT,
    error_details JSONB,
    
    -- Метаданные
    created_at TIMESTAMP NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMP NOT NULL DEFAULT NOW()
);

-- Индексы
CREATE INDEX idx_batch_jobs_batch_id ON batch_jobs(batch_id);
CREATE INDEX idx_batch_jobs_user_id ON batch_jobs(user_id);
CREATE INDEX idx_batch_jobs_company_id ON batch_jobs(company_id);
CREATE INDEX idx_batch_jobs_status ON batch_jobs(status);
CREATE INDEX idx_batch_jobs_created_at ON batch_jobs(created_at);

-- GIN индексы
CREATE INDEX idx_batch_jobs_file_list_gin ON batch_jobs USING GIN(file_list);
CREATE INDEX idx_batch_jobs_results_gin ON batch_jobs USING GIN(results);

-- Композитные индексы
CREATE INDEX idx_batch_jobs_user_status ON batch_jobs(user_id, status);
CREATE INDEX idx_batch_jobs_company_status ON batch_jobs(company_id, status);

-- Триггер для updated_at
CREATE TRIGGER update_batch_jobs_updated_at BEFORE UPDATE ON batch_jobs
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
```

### Описание полей:

- `batch_id` - Публичный ID batch задачи
- `file_list` - JSONB со списком файлов
- `results` - JSONB с результатами обработки каждого файла
- `progress` - Прогресс обработки (0.0-1.0)

---

## 12. Таблица `bank_templates`

**Назначение:** Шаблоны банков для template matching

### Схема:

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

-- Триггер для updated_at
CREATE TRIGGER update_bank_templates_updated_at BEFORE UPDATE ON bank_templates
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
```

### Структура template_data:

```json
{
    "layout": {
        "regions": [
            {
                "name": "header",
                "bbox": {"x": 0, "y": 0, "width": 100, "height": 20},
                "contains": ["bank_name", "logo"]
            }
        ]
    },
    "patterns": {
        "bank_name": ["regex_patterns"],
        "amount": ["regex_patterns"],
        "date": ["regex_patterns"]
    },
    "visual_features": {
        "colors": ["#hex_colors"],
        "fonts": ["font_names"],
        "logo_location": {"x": 10, "y": 5}
    }
}
```

---

## 13. Таблица `api_keys`

**Назначение:** API ключи для программного доступа

### Схема:

```sql
CREATE TABLE api_keys (
    id SERIAL PRIMARY KEY,
    
    -- Идентификатор ключа
    key_id VARCHAR(50) UNIQUE NOT NULL,  -- key_123
    
    -- Связи
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    
    -- Ключ (хранится как хеш)
    key_hash VARCHAR(64) NOT NULL UNIQUE,  -- SHA-256 хеш ключа
    key_prefix VARCHAR(20) NOT NULL,  -- Первые 8 символов для отображения (pk_live_abc***)
    
    -- Метаданные ключа
    name VARCHAR(255) NOT NULL,  -- Имя ключа (Production API Key)
    description TEXT,
    
    -- Права доступа
    permissions JSONB DEFAULT '{
        "documents": {"read": true, "write": true},
        "checks": {"read": true, "write": false},
        "settings": {"read": false, "write": false}
    }'::jsonb,
    
    -- Статус
    is_active BOOLEAN DEFAULT true,
    expires_at TIMESTAMP,  -- Опционально: срок действия
    
    -- Использование
    last_used_at TIMESTAMP,
    usage_count INTEGER DEFAULT 0,
    last_used_ip VARCHAR(45),
    
    -- Метаданные
    created_at TIMESTAMP NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMP NOT NULL DEFAULT NOW(),
    revoked_at TIMESTAMP,
    revoked_by INTEGER REFERENCES users(id)
);

-- Индексы
CREATE INDEX idx_api_keys_key_id ON api_keys(key_id);
CREATE INDEX idx_api_keys_user_id ON api_keys(user_id);
CREATE INDEX idx_api_keys_key_hash ON api_keys(key_hash);
CREATE INDEX idx_api_keys_is_active ON api_keys(is_active) WHERE is_active = true;
CREATE INDEX idx_api_keys_expires_at ON api_keys(expires_at) WHERE expires_at IS NOT NULL;
CREATE INDEX idx_api_keys_last_used_at ON api_keys(last_used_at);

-- GIN индекс
CREATE INDEX idx_api_keys_permissions_gin ON api_keys USING GIN(permissions);

-- Композитный индекс
CREATE INDEX idx_api_keys_user_active ON api_keys(user_id, is_active) WHERE is_active = true;

-- Триггер для updated_at
CREATE TRIGGER update_api_keys_updated_at BEFORE UPDATE ON api_keys
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
```

### Описание полей:

- `key_hash` - SHA-256 хеш ключа (полный ключ не хранится)
- `key_prefix` - Первые символы для отображения
- `permissions` - Права доступа в JSONB
- `expires_at` - Срок действия (опционально)

---

## 14. Таблица `refresh_tokens`

**Назначение:** Refresh токены для JWT аутентификации

### Схема:

```sql
CREATE TABLE refresh_tokens (
    id SERIAL PRIMARY KEY,
    
    -- Связи
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    
    -- Токен
    token_id VARCHAR(50) UNIQUE NOT NULL,  -- UUID токена
    token_hash VARCHAR(64) NOT NULL UNIQUE,  -- SHA-256 хеш токена
    
    -- Метаданные токена
    device_info JSONB,  -- Информация об устройстве
    ip_address VARCHAR(45),
    user_agent TEXT,
    
    -- Срок действия
    expires_at TIMESTAMP NOT NULL,
    
    -- Статус
    is_revoked BOOLEAN DEFAULT false,
    revoked_at TIMESTAMP,
    revoked_reason TEXT,
    
    -- Метаданные
    created_at TIMESTAMP NOT NULL DEFAULT NOW(),
    last_used_at TIMESTAMP
);

-- Индексы
CREATE INDEX idx_refresh_tokens_user_id ON refresh_tokens(user_id);
CREATE INDEX idx_refresh_tokens_token_id ON refresh_tokens(token_id);
CREATE INDEX idx_refresh_tokens_token_hash ON refresh_tokens(token_hash);
CREATE INDEX idx_refresh_tokens_expires_at ON refresh_tokens(expires_at);
CREATE INDEX idx_refresh_tokens_is_revoked ON refresh_tokens(is_revoked) WHERE is_revoked = false;

-- Композитные индексы
CREATE INDEX idx_refresh_tokens_user_active ON refresh_tokens(user_id, is_revoked, expires_at) 
    WHERE is_revoked = false AND expires_at > NOW();
```

### Описание полей:

- `token_id` - UUID токена (для отзыва)
- `token_hash` - SHA-256 хеш токена
- `expires_at` - Срок действия (обычно 24 часа)
- `is_revoked` - Отозван ли токен

---

## 15. Таблица `audit_logs`

**Назначение:** Audit логи важных событий системы

### Схема:

```sql
CREATE TABLE audit_logs (
    id SERIAL PRIMARY KEY,
    
    -- Тип события
    event_type VARCHAR(50) NOT NULL,  -- role_changed, settings_updated, user_blocked, etc.
    event_category VARCHAR(50) NOT NULL,  -- auth, settings, users, security, etc.
    
    -- Актор (кто совершил действие)
    actor_user_id INTEGER REFERENCES users(id),
    actor_email VARCHAR(255),
    actor_role VARCHAR(20),
    actor_ip_address VARCHAR(45),
    
    -- Цель действия (на что направлено действие)
    target_type VARCHAR(50),  -- user, document, setting, etc.
    target_id INTEGER,  -- ID цели
    target_email VARCHAR(255),
    target_name VARCHAR(255),
    
    -- Изменения
    changes JSONB,  -- Что изменилось: {"field": "role", "old_value": "user", "new_value": "vip"}
    
    -- Дополнительные данные
    metadata JSONB,  -- request_id, user_agent, etc.
    
    -- Результат
    success BOOLEAN DEFAULT true,
    error_message TEXT,
    
    -- Метаданные
    timestamp TIMESTAMP NOT NULL DEFAULT NOW()
);

-- Индексы
CREATE INDEX idx_audit_logs_event_type ON audit_logs(event_type);
CREATE INDEX idx_audit_logs_event_category ON audit_logs(event_category);
CREATE INDEX idx_audit_logs_actor_user_id ON audit_logs(actor_user_id);
CREATE INDEX idx_audit_logs_target_type ON audit_logs(target_type);
CREATE INDEX idx_audit_logs_target_id ON audit_logs(target_id);
CREATE INDEX idx_audit_logs_timestamp ON audit_logs(timestamp);
CREATE INDEX idx_audit_logs_success ON audit_logs(success);

-- GIN индексы
CREATE INDEX idx_audit_logs_changes_gin ON audit_logs USING GIN(changes);
CREATE INDEX idx_audit_logs_metadata_gin ON audit_logs USING GIN(metadata);

-- Композитные индексы
CREATE INDEX idx_audit_logs_category_type ON audit_logs(event_category, event_type);
CREATE INDEX idx_audit_logs_actor_timestamp ON audit_logs(actor_user_id, timestamp);
CREATE INDEX idx_audit_logs_target_timestamp ON audit_logs(target_type, target_id, timestamp);

-- Партиционирование по времени (опционально, для больших объемов)
-- CREATE TABLE audit_logs_2025_12 PARTITION OF audit_logs
--     FOR VALUES FROM ('2025-12-01') TO ('2026-01-01');
```

### Типы событий:

- `role_changed` - Изменение роли пользователя
- `user_blocked` - Блокировка пользователя
- `user_unblocked` - Разблокировка пользователя
- `settings_updated` - Изменение настроек
- `api_key_created` - Создание API ключа
- `api_key_revoked` - Отзыв API ключа
- `document_deleted` - Удаление документа
- `model_activated` - Активация модели в production
- `password_changed` - Смена пароля
- `telegram_linked` - Связывание Telegram аккаунта

---

## 16. Таблица `system_logs` (опционально)

**Примечание:** Системные логи могут храниться в файлах или в БД. Если в БД - использовать эту таблицу.

### Схема:

```sql
CREATE TABLE system_logs (
    id BIGSERIAL PRIMARY KEY,
    
    -- Уровень и категория
    level VARCHAR(20) NOT NULL CHECK (level IN ('DEBUG', 'INFO', 'WARNING', 'ERROR', 'CRITICAL')),
    logger VARCHAR(255) NOT NULL,  -- api.document_upload, ml.inference, etc.
    category VARCHAR(50),  -- api, auth, documents, ml, system
    
    -- Сообщение
    message TEXT NOT NULL,
    
    -- Контекст
    correlation_id VARCHAR(50),  -- Для трассировки запросов
    user_id INTEGER REFERENCES users(id),
    company_id INTEGER REFERENCES companies(id),
    document_id INTEGER REFERENCES documents(id),
    
    -- Дополнительные данные
    context JSONB,  -- Дополнительный контекст
    
    -- Ошибки
    error_type VARCHAR(100),
    error_message TEXT,
    stack_trace TEXT,
    
    -- Метаданные
    timestamp TIMESTAMP NOT NULL DEFAULT NOW(),
    ip_address VARCHAR(45),
    user_agent TEXT
);

-- Индексы
CREATE INDEX idx_system_logs_level ON system_logs(level);
CREATE INDEX idx_system_logs_logger ON system_logs(logger);
CREATE INDEX idx_system_logs_category ON system_logs(category);
CREATE INDEX idx_system_logs_correlation_id ON system_logs(correlation_id);
CREATE INDEX idx_system_logs_user_id ON system_logs(user_id);
CREATE INDEX idx_system_logs_document_id ON system_logs(document_id);
CREATE INDEX idx_system_logs_timestamp ON system_logs(timestamp);

-- GIN индекс
CREATE INDEX idx_system_logs_context_gin ON system_logs USING GIN(context);

-- Композитные индексы
CREATE INDEX idx_system_logs_level_timestamp ON system_logs(level, timestamp);
CREATE INDEX idx_system_logs_category_timestamp ON system_logs(category, timestamp);

-- Партиционирование по времени (рекомендуется для больших объемов)
-- CREATE TABLE system_logs_2025_12 PARTITION OF system_logs
--     FOR VALUES FROM ('2025-12-01') TO ('2026-01-01');
```

**Примечание:** Для production рекомендуется партиционирование по месяцам и хранение только последних 30 дней в БД, остальное в файлах/Loki.

---

## 🔗 Связи между таблицами

### Диаграмма связей:

```
companies (1) ──< (N) users
companies (1) ──< (N) documents (через users, denormalized)

users (1) ──< (N) documents
users (1) ──< (N) document_labels
users (1) ──< (N) api_keys
users (1) ──< (N) refresh_tokens
users (1) ──< (N) batch_jobs
users (1) ──< (N) notifications
users (1) ──< (N) export_jobs
users (1) ──< (N) user_sessions (опционально)
users (1) ──< (N) audit_logs (actor)
users (1) ──< (N) audit_logs (target)
users (1) ──< (N) companies (created_by)

documents (1) ──< (N) document_labels
documents (1) ──< (N) training_data
documents (1) ──< (N) notifications (related_document_id)
documents (N) ──< (1) batch_jobs (batch_job_id)

batch_jobs (1) ──< (N) documents
batch_jobs (1) ──< (N) notifications (related_batch_job_id)
batch_jobs (1) ──< (N) export_jobs (source_batch_job_id)

model_versions (1) ──< (N) model_versions (parent_version)

ai_settings (1) ──< (N) ai_settings_history
system_settings (1) ──< (N) system_settings_history
```

---

## 📊 Индексы для производительности

### Критичные индексы (уже добавлены выше):

1. **users:**
   - `idx_users_email` - для поиска по email
   - `idx_users_telegram_id` - для поиска по Telegram ID
   - `idx_users_company_id` - для фильтрации по компании
   - `idx_users_role` - для фильтрации по роли

2. **documents:**
   - `idx_documents_user_id` - для поиска документов пользователя
   - `idx_documents_company_id` - для фильтрации по компании
   - `idx_documents_status` - для фильтрации по статусу
   - `idx_documents_authenticity_status` - для фильтрации по подлинности
   - `idx_documents_extracted_date` - для фильтрации по дате
   - GIN индексы для JSONB полей

3. **batch_jobs:**
   - `idx_batch_jobs_user_id` - для поиска batch задач пользователя
   - `idx_batch_jobs_status` - для фильтрации по статусу

4. **audit_logs:**
   - `idx_audit_logs_timestamp` - для фильтрации по времени
   - `idx_audit_logs_event_type` - для фильтрации по типу события

---

## 🔄 Миграции

### Использование Alembic:

**Структура миграций:**
```
alembic/
├── versions/
│   ├── 001_initial_schema.py
│   ├── 002_add_indexes.py
│   └── ...
└── env.py
```

**Naming convention:**
- `001_initial_schema.py` - начальная схема
- `002_add_users_table.py` - добавление таблицы users
- `003_add_documents_table.py` - добавление таблицы documents
- `004_add_indexes.py` - добавление индексов
- `005_add_foreign_keys.py` - добавление внешних ключей

---

## 📝 Примеры данных

### Пример записи в users:

```sql
INSERT INTO users (
    email, password_hash, telegram_id, telegram_username,
    first_name, last_name, company_id, role
) VALUES (
    'user@example.com',
    '$argon2id$v=19$m=65536,t=3,p=4$...',  -- Argon2id hash
    123456789,
    'username',
    'Иван',
    'Иванов',
    1,
    'user'
);
```

### Пример записи в documents:

```sql
INSERT INTO documents (
    document_id, user_id, company_id,
    filename, original_filename, file_path, file_size,
    status, authenticity_status, authenticity_score,
    extracted_amount, extracted_currency, extracted_date,
    metadata_analysis, visual_analysis, extracted_data
) VALUES (
    'doc_12345',
    1,
    1,
    'check_20250115_143025.pdf',
    'check.pdf',
    'storage/documents/1/1/doc_12345/original.pdf',
    1024000,
    'completed',
    'suspicious',
    0.65,
    1234.56,
    'RUB',
    '2025-01-15',
    '{"producer": "Adobe Acrobat", "metadata_score": 0.80}'::jsonb,
    '{"has_anomalies": true, "anomaly_score": 0.75}'::jsonb,
    '{"amount": {"value": 1234.56, "status": "extracted"}}'::jsonb
);
```

---

## ✅ Резюме схемы БД

### Всего таблиц: 22 (+ 1 опциональная)

**Основные таблицы:**
1. ✅ `users` - Пользователи (веб + Telegram) - **telegram_id присутствует**
2. ✅ `companies` - Компании/организации
3. ✅ `documents` - Документы (PDF чеки) и результаты анализа
4. ✅ `document_labels` - Разметка документов для обучения

**ML таблицы:**
5. ✅ `model_versions` - Версии ML моделей
6. ✅ `training_data` - Данные для обучения моделей
7. ✅ `bank_templates` - Шаблоны банков

**Настройки:**
8. ✅ `ai_settings` - Настройки AI системы
9. ✅ `ai_settings_history` - История изменений настроек AI
10. ✅ `rate_limiting_settings` - Настройки rate limiting
11. ✅ `batch_processing_settings` - Настройки batch processing
12. ✅ `system_settings` - Общие настройки системы
13. ✅ `system_settings_history` - История изменений системных настроек

**Обработка:**
14. ✅ `batch_jobs` - Задачи массовой обработки
15. ✅ `export_jobs` - Задачи экспорта данных

**Аутентификация:**
16. ✅ `api_keys` - API ключи пользователей
17. ✅ `refresh_tokens` - Refresh токены для JWT
18. ✅ `user_sessions` - Активные сессии пользователей (опционально)

**Уведомления и логи:**
19. ✅ `notifications` - Уведомления пользователей
20. ✅ `audit_logs` - Audit логи (важные события)
21. ✅ `system_logs` - Системные логи (опционально, рекомендуется файлы/Loki)

**Хранилище:**
22. ✅ `file_storage` - Дедупликация файлов (опционально)

**Дополнительно:**
23. ✅ `rate_limit_logs` - Логи rate limiting (опционально, для аналитики)

### Ключевые особенности:

- ✅ **telegram_id** - присутствует в таблице `users` с индексом и UNIQUE constraint
- ✅ Все связи определены через FOREIGN KEY
- ✅ Индексы для производительности (BTREE, GIN, композитные)
- ✅ GIN индексы для JSONB полей (быстрый поиск в JSON)
- ✅ Триггеры для автоматического обновления `updated_at`
- ✅ Триггеры для автоматического создания истории настроек
- ✅ CHECK constraints для валидации данных
- ✅ Поддержка партиционирования для больших таблиц (documents, audit_logs, system_logs, notifications, export_jobs)
- ✅ Полнотекстовый поиск (FTS) для текстовых полей
- ✅ Материализованные представления для статистики
- ✅ Функции для часто используемых операций
- ✅ Представления (Views) для упрощения запросов
- ✅ Soft delete поддержка (рекомендации по `deleted_at`)
- ✅ История изменений настроек (аудит и откат)

---

## 17. Таблица `ai_settings_history`

**Назначение:** История изменений настроек AI (для аудита и отката)

### Схема:

```sql
CREATE TABLE ai_settings_history (
    id SERIAL PRIMARY KEY,
    
    -- Связь с настройками
    ai_settings_id INTEGER NOT NULL REFERENCES ai_settings(id) ON DELETE CASCADE,
    category VARCHAR(50) NOT NULL,
    
    -- Версия настроек
    version INTEGER NOT NULL,
    
    -- Настройки (JSONB) - снимок настроек на момент изменения
    settings JSONB NOT NULL,
    
    -- Кто и когда изменил
    changed_by INTEGER REFERENCES users(id),
    changed_at TIMESTAMP NOT NULL DEFAULT NOW(),
    
    -- Комментарий к изменению
    change_reason TEXT,
    
    -- Метаданные
    metadata JSONB  -- Дополнительная информация об изменении
);

-- Индексы
CREATE INDEX idx_ai_settings_history_ai_settings_id ON ai_settings_history(ai_settings_id);
CREATE INDEX idx_ai_settings_history_category ON ai_settings_history(category);
CREATE INDEX idx_ai_settings_history_version ON ai_settings_history(version);
CREATE INDEX idx_ai_settings_history_changed_at ON ai_settings_history(changed_at);
CREATE INDEX idx_ai_settings_history_changed_by ON ai_settings_history(changed_by);

-- Композитные индексы
CREATE INDEX idx_ai_settings_history_category_version ON ai_settings_history(category, version);
CREATE INDEX idx_ai_settings_history_settings_id_version ON ai_settings_history(ai_settings_id, version);

-- GIN индекс
CREATE INDEX idx_ai_settings_history_settings_gin ON ai_settings_history USING GIN(settings);
```

### Триггер для автоматического создания истории:

```sql
CREATE OR REPLACE FUNCTION create_ai_settings_history()
RETURNS TRIGGER AS $$
BEGIN
    -- Создаем запись в истории при изменении настроек
    INSERT INTO ai_settings_history (
        ai_settings_id, category, version, settings, changed_by, changed_at
    ) VALUES (
        NEW.id, NEW.category, NEW.version, NEW.settings, NEW.updated_by, NOW()
    );
    RETURN NEW;
END;
$$ language 'plpgsql';

CREATE TRIGGER ai_settings_history_trigger AFTER UPDATE ON ai_settings
    FOR EACH ROW
    WHEN (OLD.settings IS DISTINCT FROM NEW.settings)
    EXECUTE FUNCTION create_ai_settings_history();
```

---

## 18. Таблица `system_settings_history`

**Назначение:** История изменений системных настроек

### Схема:

```sql
CREATE TABLE system_settings_history (
    id SERIAL PRIMARY KEY,
    
    -- Связь с настройками
    system_settings_id INTEGER NOT NULL REFERENCES system_settings(id) ON DELETE CASCADE,
    setting_key VARCHAR(100) NOT NULL,
    
    -- Версия
    version INTEGER NOT NULL,
    
    -- Значения (старое и новое)
    old_value JSONB,
    new_value JSONB NOT NULL,
    
    -- Кто и когда изменил
    changed_by INTEGER REFERENCES users(id),
    changed_at TIMESTAMP NOT NULL DEFAULT NOW(),
    
    -- Комментарий
    change_reason TEXT,
    
    -- Метаданные
    metadata JSONB
);

-- Индексы
CREATE INDEX idx_system_settings_history_settings_id ON system_settings_history(system_settings_id);
CREATE INDEX idx_system_settings_history_setting_key ON system_settings_history(setting_key);
CREATE INDEX idx_system_settings_history_changed_at ON system_settings_history(changed_at);
CREATE INDEX idx_system_settings_history_changed_by ON system_settings_history(changed_by);

-- Композитные индексы
CREATE INDEX idx_system_settings_history_key_version ON system_settings_history(setting_key, version);

-- GIN индексы
CREATE INDEX idx_system_settings_history_old_value_gin ON system_settings_history USING GIN(old_value);
CREATE INDEX idx_system_settings_history_new_value_gin ON system_settings_history USING GIN(new_value);
```

### Триггер:

```sql
CREATE OR REPLACE FUNCTION create_system_settings_history()
RETURNS TRIGGER AS $$
BEGIN
    INSERT INTO system_settings_history (
        system_settings_id, setting_key, version, old_value, new_value, changed_by, changed_at
    ) VALUES (
        NEW.id, NEW.setting_key, NEW.version, OLD.setting_value, NEW.setting_value, NEW.updated_by, NOW()
    );
    RETURN NEW;
END;
$$ language 'plpgsql';

CREATE TRIGGER system_settings_history_trigger AFTER UPDATE ON system_settings
    FOR EACH ROW
    WHEN (OLD.setting_value IS DISTINCT FROM NEW.setting_value)
    EXECUTE FUNCTION create_system_settings_history();
```

---

## 19. Таблица `notifications`

**Назначение:** Хранение уведомлений для пользователей

### Схема:

```sql
CREATE TABLE notifications (
    id SERIAL PRIMARY KEY,
    
    -- Связи
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    
    -- Тип уведомления
    notification_type VARCHAR(50) NOT NULL,  -- document_processed, document_failed, batch_completed, system_alert, etc.
    category VARCHAR(50),  -- documents, system, security, etc.
    
    -- Заголовок и сообщение
    title VARCHAR(255) NOT NULL,
    message TEXT NOT NULL,
    
    -- Связанные данные
    related_document_id INTEGER REFERENCES documents(id) ON DELETE SET NULL,
    related_batch_job_id INTEGER REFERENCES batch_jobs(id) ON DELETE SET NULL,
    related_data JSONB,  -- Дополнительные данные
    
    -- Статус
    is_read BOOLEAN DEFAULT false,
    read_at TIMESTAMP,
    
    -- Приоритет
    priority VARCHAR(20) DEFAULT 'normal' CHECK (priority IN ('low', 'normal', 'high', 'urgent')),
    
    -- Каналы доставки
    sent_via JSONB DEFAULT '{
        "email": false,
        "telegram": false,
        "web": true
    }'::jsonb,
    
    -- Метаданные
    created_at TIMESTAMP NOT NULL DEFAULT NOW(),
    expires_at TIMESTAMP,  -- Опционально: срок действия уведомления
    
    -- Действия (кнопки в уведомлении)
    actions JSONB  -- [{"label": "Посмотреть", "url": "/documents/123"}]
);

-- Индексы
CREATE INDEX idx_notifications_user_id ON notifications(user_id);
CREATE INDEX idx_notifications_user_unread ON notifications(user_id, is_read) WHERE is_read = false;
CREATE INDEX idx_notifications_type ON notifications(notification_type);
CREATE INDEX idx_notifications_category ON notifications(category);
CREATE INDEX idx_notifications_priority ON notifications(priority);
CREATE INDEX idx_notifications_created_at ON notifications(created_at);
CREATE INDEX idx_notifications_expires_at ON notifications(expires_at) WHERE expires_at IS NOT NULL;

-- GIN индексы
CREATE INDEX idx_notifications_related_data_gin ON notifications USING GIN(related_data);
CREATE INDEX idx_notifications_actions_gin ON notifications USING GIN(actions);

-- Композитные индексы
CREATE INDEX idx_notifications_user_created ON notifications(user_id, created_at DESC);
CREATE INDEX idx_notifications_user_type ON notifications(user_id, notification_type);
```

### Описание полей:

- `notification_type` - Тип уведомления (document_processed, batch_completed и т.д.)
- `is_read` - Прочитано ли уведомление
- `priority` - Приоритет (low, normal, high, urgent)
- `sent_via` - Каналы доставки (email, telegram, web)
- `actions` - Кнопки действий в уведомлении

---

## 20. Таблица `export_jobs`

**Назначение:** История экспортов данных (результаты анализа, статистика)

### Схема:

```sql
CREATE TABLE export_jobs (
    id SERIAL PRIMARY KEY,
    
    -- Идентификатор
    export_id VARCHAR(50) UNIQUE NOT NULL,  -- export_12345
    
    -- Связи
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    company_id INTEGER REFERENCES companies(id) ON DELETE SET NULL,
    
    -- Тип экспорта
    export_type VARCHAR(50) NOT NULL,  -- document_result, statistics, batch_results, etc.
    export_format VARCHAR(20) NOT NULL CHECK (export_format IN ('pdf', 'excel', 'json', 'csv')),
    
    -- Что экспортируется
    source_type VARCHAR(50) NOT NULL CHECK (
        source_type IN ('document', 'batch_job', 'user_stats', 'company_stats')
    ),  -- Тип источника экспорта
    source_id INTEGER,  -- ID источника (document_id, batch_job_id, user_id, company_id)
    source_document_id INTEGER REFERENCES documents(id) ON DELETE SET NULL,  -- Если source_type = 'document'
    source_batch_job_id INTEGER REFERENCES batch_jobs(id) ON DELETE SET NULL,  -- Если source_type = 'batch_job'
    filters JSONB,  -- Фильтры примененные при экспорте
    
    -- Статус
    status VARCHAR(20) NOT NULL DEFAULT 'pending' CHECK (
        status IN ('pending', 'processing', 'completed', 'failed', 'expired')
    ),
    
    -- Файл результата
    file_path TEXT,  -- Путь к экспортированному файлу
    file_size BIGINT,
    file_hash VARCHAR(64),
    
    -- Ошибки
    error_message TEXT,
    error_details JSONB,
    
    -- Метаданные
    created_at TIMESTAMP NOT NULL DEFAULT NOW(),
    completed_at TIMESTAMP,
    expires_at TIMESTAMP,  -- Срок действия файла (обычно 7 дней)
    download_count INTEGER DEFAULT 0,
    last_downloaded_at TIMESTAMP,
    
    -- Ограничения для согласованности source_type и source_id
    CONSTRAINT export_jobs_source_consistency_check CHECK (
        (source_type = 'document' AND source_document_id IS NOT NULL AND source_batch_job_id IS NULL) OR
        (source_type = 'batch_job' AND source_batch_job_id IS NOT NULL AND source_document_id IS NULL) OR
        (source_type IN ('user_stats', 'company_stats') AND source_document_id IS NULL AND source_batch_job_id IS NULL)
    )
);

-- Индексы
CREATE INDEX idx_export_jobs_export_id ON export_jobs(export_id);
CREATE INDEX idx_export_jobs_user_id ON export_jobs(user_id);
CREATE INDEX idx_export_jobs_company_id ON export_jobs(company_id);
CREATE INDEX idx_export_jobs_status ON export_jobs(status);
CREATE INDEX idx_export_jobs_export_type ON export_jobs(export_type);
CREATE INDEX idx_export_jobs_export_format ON export_jobs(export_format);
CREATE INDEX idx_export_jobs_created_at ON export_jobs(created_at);
CREATE INDEX idx_export_jobs_expires_at ON export_jobs(expires_at) WHERE expires_at IS NOT NULL;

-- GIN индексы
CREATE INDEX idx_export_jobs_filters_gin ON export_jobs USING GIN(filters);
CREATE INDEX idx_export_jobs_error_details_gin ON export_jobs USING GIN(error_details);

-- Композитные индексы
CREATE INDEX idx_export_jobs_user_status ON export_jobs(user_id, status);
CREATE INDEX idx_export_jobs_user_created ON export_jobs(user_id, created_at DESC);
CREATE INDEX idx_export_jobs_source_type_id ON export_jobs(source_type, source_id);
CREATE INDEX idx_export_jobs_source_document ON export_jobs(source_document_id) WHERE source_document_id IS NOT NULL;
CREATE INDEX idx_export_jobs_source_batch ON export_jobs(source_batch_job_id) WHERE source_batch_job_id IS NOT NULL;
CREATE INDEX idx_export_jobs_source_type_id ON export_jobs(source_type, source_id);
CREATE INDEX idx_export_jobs_source_document ON export_jobs(source_document_id) WHERE source_document_id IS NOT NULL;
CREATE INDEX idx_export_jobs_source_batch ON export_jobs(source_batch_job_id) WHERE source_batch_job_id IS NOT NULL;
```

### Описание полей:

- `export_type` - Тип экспорта (document_result, statistics, batch_results)
- `export_format` - Формат (pdf, excel, json, csv)
- `filters` - Примененные фильтры в JSONB
- `expires_at` - Срок действия файла (автоматическая очистка)

---

## 21. Таблица `file_storage` (опционально)

**Назначение:** Дедупликация файлов - хранение уникальных файлов и ссылок на них

### Схема:

```sql
CREATE TABLE file_storage (
    id SERIAL PRIMARY KEY,
    
    -- Хеш файла (для дедупликации)
    file_hash VARCHAR(64) NOT NULL UNIQUE,  -- SHA-256
    
    -- Файл
    file_path TEXT NOT NULL UNIQUE,  -- Путь к уникальному файлу
    file_size BIGINT NOT NULL,
    mime_type VARCHAR(100) DEFAULT 'application/pdf',
    
    -- Метаданные файла
    metadata JSONB,  -- Дополнительные метаданные
    
    -- Статистика использования
    reference_count INTEGER DEFAULT 0,  -- Сколько документов ссылаются на этот файл
    first_seen_at TIMESTAMP NOT NULL DEFAULT NOW(),
    last_used_at TIMESTAMP,
    
    -- Безопасность
    is_quarantined BOOLEAN DEFAULT false,  -- На карантине (подозрительный файл)
    quarantine_reason TEXT,
    
    -- Метаданные
    created_at TIMESTAMP NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMP NOT NULL DEFAULT NOW()
);

-- Индексы
CREATE INDEX idx_file_storage_file_hash ON file_storage(file_hash);
CREATE INDEX idx_file_storage_reference_count ON file_storage(reference_count);
CREATE INDEX idx_file_storage_is_quarantined ON file_storage(is_quarantined) WHERE is_quarantined = true;
CREATE INDEX idx_file_storage_first_seen_at ON file_storage(first_seen_at);
CREATE INDEX idx_file_storage_last_used_at ON file_storage(last_used_at);

-- GIN индекс
CREATE INDEX idx_file_storage_metadata_gin ON file_storage USING GIN(metadata);

-- Триггер для updated_at
CREATE TRIGGER update_file_storage_updated_at BEFORE UPDATE ON file_storage
    FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();
```

### Использование:

Если используется дедупликация:
- `documents.file_hash` ссылается на `file_storage.file_hash`
- При удалении документа уменьшается `reference_count`
- Файл удаляется физически когда `reference_count = 0`

---

## 22. Таблица `user_sessions` (опционально)

**Назначение:** Активные сессии пользователей (для отслеживания и управления)

### Схема:

```sql
CREATE TABLE user_sessions (
    id SERIAL PRIMARY KEY,
    
    -- Связи
    user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    
    -- Сессия
    session_id VARCHAR(100) UNIQUE NOT NULL,  -- UUID сессии
    device_info JSONB,  -- Информация об устройстве
    ip_address VARCHAR(45),
    user_agent TEXT,
    location JSONB,  -- Геолокация (опционально)
    
    -- Статус
    is_active BOOLEAN DEFAULT true,
    last_activity_at TIMESTAMP NOT NULL DEFAULT NOW(),
    
    -- Срок действия
    expires_at TIMESTAMP NOT NULL,
    
    -- Метаданные
    created_at TIMESTAMP NOT NULL DEFAULT NOW(),
    closed_at TIMESTAMP,
    closed_reason VARCHAR(50)  -- logout, timeout, forced, etc.
);

-- Индексы
CREATE INDEX idx_user_sessions_user_id ON user_sessions(user_id);
CREATE INDEX idx_user_sessions_session_id ON user_sessions(session_id);
CREATE INDEX idx_user_sessions_is_active ON user_sessions(is_active) WHERE is_active = true;
CREATE INDEX idx_user_sessions_expires_at ON user_sessions(expires_at);
CREATE INDEX idx_user_sessions_last_activity_at ON user_sessions(last_activity_at);

-- GIN индексы
CREATE INDEX idx_user_sessions_device_info_gin ON user_sessions USING GIN(device_info);
CREATE INDEX idx_user_sessions_location_gin ON user_sessions USING GIN(location);

-- Композитные индексы
CREATE INDEX idx_user_sessions_user_active ON user_sessions(user_id, is_active, expires_at) 
    WHERE is_active = true AND expires_at > NOW();
```

**Примечание:** Эта таблица опциональна. Можно использовать только JWT токены без хранения сессий в БД.

---

## 🔄 Дополнительные улучшения схемы

### Soft Delete (мягкое удаление)

**Рекомендация:** Добавить поле `deleted_at` для важных таблиц для возможности восстановления.

**Таблицы с soft delete:**
- `users` - для возможности восстановления аккаунтов
- `documents` - для возможности восстановления документов
- `companies` - для возможности восстановления компаний

**Пример для таблицы `users`:**
```sql
-- Добавить поле deleted_at
ALTER TABLE users ADD COLUMN deleted_at TIMESTAMP;

-- Индекс для фильтрации удаленных
CREATE INDEX idx_users_deleted_at ON users(deleted_at) WHERE deleted_at IS NULL;

-- Обновить CHECK constraint
ALTER TABLE users DROP CONSTRAINT users_email_or_telegram_check;
ALTER TABLE users ADD CONSTRAINT users_email_or_telegram_check CHECK (
    (email IS NOT NULL OR telegram_id IS NOT NULL) AND deleted_at IS NULL
);
```

**Пример для таблицы `documents`:**
```sql
ALTER TABLE documents ADD COLUMN deleted_at TIMESTAMP;
CREATE INDEX idx_documents_deleted_at ON documents(deleted_at) WHERE deleted_at IS NULL;
```

---

### Полнотекстовый поиск

**Добавить полнотекстовый поиск для:**

1. **documents.ocr_text** - уже добавлен выше
2. **documents.original_filename** - поиск по имени файла
3. **users.email, users.first_name, users.last_name** - поиск пользователей
4. **companies.name, companies.description** - поиск компаний

**Примеры:**
```sql
-- Полнотекстовый поиск по имени файла
CREATE INDEX idx_documents_filename_fts ON documents USING GIN(to_tsvector('russian', original_filename));

-- Полнотекстовый поиск по пользователям
CREATE INDEX idx_users_name_fts ON users USING GIN(
    to_tsvector('russian', COALESCE(first_name, '') || ' ' || COALESCE(last_name, '') || ' ' || COALESCE(email, ''))
);

-- Полнотекстовый поиск по компаниям
CREATE INDEX idx_companies_name_fts ON companies USING GIN(
    to_tsvector('russian', name || ' ' || COALESCE(description, ''))
);
```

---

### Партиционирование таблиц

**Рекомендация:** Партиционирование по времени для больших таблиц.

**Таблицы для партиционирования:**

1. **documents** - по `created_at` (по месяцам)
2. **audit_logs** - по `timestamp` (по месяцам)
3. **system_logs** - по `timestamp` (по месяцам)
4. **notifications** - по `created_at` (по месяцам)
5. **export_jobs** - по `created_at` (по месяцам)

**Пример партиционирования для documents:**
```sql
-- Создание партиционированной таблицы
CREATE TABLE documents (
    -- ... поля ...
    created_at TIMESTAMP NOT NULL DEFAULT NOW()
) PARTITION BY RANGE (created_at);

-- Создание партиций по месяцам
CREATE TABLE documents_2025_12 PARTITION OF documents
    FOR VALUES FROM ('2025-12-01') TO ('2026-01-01');

CREATE TABLE documents_2026_01 PARTITION OF documents
    FOR VALUES FROM ('2026-01-01') TO ('2026-02-01');

-- Автоматическое создание партиций (через функцию или cron)
```

---

### Материализованные представления для статистики

**Рекомендация:** Создать материализованные представления для часто запрашиваемой статистики.

**Примеры:**

```sql
-- Статистика пользователя (обновляется раз в час)
CREATE MATERIALIZED VIEW user_statistics AS
SELECT 
    u.id AS user_id,
    u.company_id,
    COUNT(d.id) AS total_documents,
    COUNT(CASE WHEN d.status = 'completed' THEN 1 END) AS completed_documents,
    COUNT(CASE WHEN d.authenticity_status = 'authentic' THEN 1 END) AS authentic_documents,
    COUNT(CASE WHEN d.authenticity_status = 'suspicious' THEN 1 END) AS suspicious_documents,
    COUNT(CASE WHEN d.authenticity_status = 'fake' THEN 1 END) AS fake_documents,
    AVG(d.processing_time_ms) AS avg_processing_time_ms,
    MAX(d.created_at) AS last_document_at
FROM users u
LEFT JOIN documents d ON d.user_id = u.id AND d.deleted_at IS NULL
WHERE u.deleted_at IS NULL
GROUP BY u.id, u.company_id;

CREATE UNIQUE INDEX idx_user_statistics_user_id ON user_statistics(user_id);

-- Обновление материализованного представления (через cron или триггер)
-- REFRESH MATERIALIZED VIEW CONCURRENTLY user_statistics;
```

---

### Функции для часто используемых операций

**Рекомендация:** Создать функции для упрощения запросов.

**Примеры:**

```sql
-- Функция для получения статистики пользователя
CREATE OR REPLACE FUNCTION get_user_statistics(p_user_id INTEGER)
RETURNS TABLE (
    total_documents BIGINT,
    completed_documents BIGINT,
    authentic_documents BIGINT,
    suspicious_documents BIGINT,
    fake_documents BIGINT,
    avg_processing_time_ms NUMERIC
) AS $$
BEGIN
    RETURN QUERY
    SELECT 
        COUNT(*)::BIGINT,
        COUNT(*) FILTER (WHERE status = 'completed')::BIGINT,
        COUNT(*) FILTER (WHERE authenticity_status = 'authentic')::BIGINT,
        COUNT(*) FILTER (WHERE authenticity_status = 'suspicious')::BIGINT,
        COUNT(*) FILTER (WHERE authenticity_status = 'fake')::BIGINT,
        AVG(processing_time_ms)
    FROM documents
    WHERE user_id = p_user_id AND deleted_at IS NULL;
END;
$$ LANGUAGE plpgsql;

-- Функция для проверки rate limit
CREATE OR REPLACE FUNCTION check_rate_limit(
    p_user_id INTEGER,
    p_operation VARCHAR,
    p_limit_value INTEGER,
    p_window_seconds INTEGER
) RETURNS BOOLEAN AS $$
DECLARE
    v_count INTEGER;
BEGIN
    -- Проверка количества запросов в окне времени
    SELECT COUNT(*) INTO v_count
    FROM rate_limit_logs
    WHERE user_id = p_user_id
      AND operation = p_operation
      AND created_at > NOW() - (p_window_seconds || ' seconds')::INTERVAL;
    
    RETURN v_count < p_limit_value;
END;
$$ LANGUAGE plpgsql;
```

---

### Таблица `rate_limit_logs` (для отслеживания rate limits)

**Назначение:** Логирование запросов для rate limiting (хранится в Redis, но может быть в БД для аналитики)

### Схема:

```sql
CREATE TABLE rate_limit_logs (
    id BIGSERIAL PRIMARY KEY,
    
    -- Связи
    user_id INTEGER REFERENCES users(id) ON DELETE CASCADE,
    company_id INTEGER REFERENCES companies(id) ON DELETE SET NULL,
    
    -- Операция
    operation VARCHAR(50) NOT NULL,  -- document_upload, api_calls, etc.
    endpoint VARCHAR(255),  -- API endpoint
    
    -- IP адрес
    ip_address VARCHAR(45),
    
    -- Результат
    allowed BOOLEAN NOT NULL,
    limit_exceeded BOOLEAN DEFAULT false,
    
    -- Метаданные
    created_at TIMESTAMP NOT NULL DEFAULT NOW()
);

-- Индексы
CREATE INDEX idx_rate_limit_logs_user_id ON rate_limit_logs(user_id);
CREATE INDEX idx_rate_limit_logs_operation ON rate_limit_logs(operation);
CREATE INDEX idx_rate_limit_logs_created_at ON rate_limit_logs(created_at);
CREATE INDEX idx_rate_limit_logs_ip_address ON rate_limit_logs(ip_address);
CREATE INDEX idx_rate_limit_logs_limit_exceeded ON rate_limit_logs(limit_exceeded) WHERE limit_exceeded = true;

-- Композитные индексы
CREATE INDEX idx_rate_limit_logs_user_operation_created ON rate_limit_logs(user_id, operation, created_at DESC);
CREATE INDEX idx_rate_limit_logs_ip_created ON rate_limit_logs(ip_address, created_at DESC);

-- Партиционирование по времени (по дням или неделям)
-- CREATE TABLE rate_limit_logs_2025_12_14 PARTITION OF rate_limit_logs
--     FOR VALUES FROM ('2025-12-14') TO ('2025-12-15');
```

**Примечание:** Эта таблица опциональна. Основное хранение rate limit счетчиков в Redis, БД используется для аналитики.

---

## 🔍 Дополнительные индексы для производительности

### Для таблицы `documents`:

```sql
-- Индекс для поиска по диапазону дат
CREATE INDEX idx_documents_created_date_range ON documents(created_at DESC) 
    WHERE status = 'completed';

-- Индекс для поиска по банку и статусу подлинности
CREATE INDEX idx_documents_bank_authenticity ON documents(extracted_bank, authenticity_status) 
    WHERE extracted_bank IS NOT NULL;

-- Индекс для поиска документов с низкой уверенностью (для переобучения)
CREATE INDEX idx_documents_low_confidence ON documents(authenticity_confidence) 
    WHERE authenticity_confidence < 0.7 AND status = 'completed';
```

### Для таблицы `users`:

```sql
-- Индекс для поиска неактивных пользователей
CREATE INDEX idx_users_inactive ON users(is_active, last_login_at) 
    WHERE is_active = false;

-- Индекс для поиска пользователей без Telegram
CREATE INDEX idx_users_no_telegram ON users(company_id, role) 
    WHERE telegram_id IS NULL AND email IS NOT NULL;
```

### Для таблицы `training_data`:

```sql
-- Индекс для поиска неиспользованных данных высокого качества
CREATE INDEX idx_training_data_unused_quality ON training_data(quality_score, used_in_training) 
    WHERE used_in_training = false AND quality_score >= 0.8;
```

---

## 🔐 Дополнительные ограничения безопасности

### Для таблицы `users`:

```sql
-- Проверка что заблокированный пользователь не может быть активным
ALTER TABLE users ADD CONSTRAINT users_blocked_check CHECK (
    (is_blocked = true AND is_active = false) OR (is_blocked = false)
);

-- Проверка что email верифицирован если есть пароль
ALTER TABLE users ADD CONSTRAINT users_email_verified_check CHECK (
    (password_hash IS NULL) OR (email IS NOT NULL AND email_verified = true)
);
```

### Для таблицы `documents`:

```sql
-- Проверка что завершенные документы имеют результаты
ALTER TABLE documents ADD CONSTRAINT documents_completed_check CHECK (
    (status != 'completed') OR (
        authenticity_status IS NOT NULL AND 
        authenticity_score IS NOT NULL
    )
);
```

---

## 📊 Представления (Views) для упрощения запросов

### View для документов с полной информацией:

```sql
CREATE OR REPLACE VIEW documents_full AS
SELECT 
    d.*,
    u.email AS user_email,
    u.first_name AS user_first_name,
    u.last_name AS user_last_name,
    u.role AS user_role,
    c.name AS company_name,
    COUNT(dl.id) AS labels_count,
    MAX(dl.created_at) AS last_labeled_at
FROM documents d
LEFT JOIN users u ON d.user_id = u.id
LEFT JOIN companies c ON d.company_id = c.id
LEFT JOIN document_labels dl ON d.id = dl.document_id AND dl.is_current = true
WHERE d.deleted_at IS NULL AND u.deleted_at IS NULL
GROUP BY d.id, u.email, u.first_name, u.last_name, u.role, c.name;
```

### View для статистики компаний:

```sql
CREATE OR REPLACE VIEW company_statistics AS
SELECT 
    c.id AS company_id,
    c.name AS company_name,
    COUNT(DISTINCT u.id) AS total_users,
    COUNT(DISTINCT d.id) AS total_documents,
    COUNT(DISTINCT CASE WHEN d.status = 'completed' THEN d.id END) AS completed_documents,
    COUNT(DISTINCT CASE WHEN d.authenticity_status = 'authentic' THEN d.id END) AS authentic_documents,
    AVG(d.processing_time_ms) AS avg_processing_time_ms,
    MAX(d.created_at) AS last_document_at
FROM companies c
LEFT JOIN users u ON c.id = u.company_id AND u.deleted_at IS NULL
LEFT JOIN documents d ON u.id = d.user_id AND d.deleted_at IS NULL
WHERE c.is_active = true
GROUP BY c.id, c.name;
```

---

## 🔄 Обновленная структура связей

### Полная диаграмма связей:

```
companies (1) ──< (N) users
users (1) ──< (N) documents
users (1) ──< (N) document_labels
users (1) ──< (N) api_keys
users (1) ──< (N) refresh_tokens
users (1) ──< (N) batch_jobs
users (1) ──< (N) notifications
users (1) ──< (N) export_jobs
users (1) ──< (N) user_sessions
users (1) ──< (N) audit_logs (actor)
users (1) ──< (N) audit_logs (target)
users (1) ──< (N) ai_settings_history (changed_by)
users (1) ──< (N) system_settings_history (changed_by)

documents (1) ──< (N) document_labels
documents (1) ──< (N) training_data
documents (1) ──< (N) notifications (related_document_id)
documents (1) ──< (N) export_jobs (source_document_id)
documents (N) ──< (1) batch_jobs (batch_job_id)
documents (1) ──< (N) export_jobs (source_id)

model_versions (1) ──< (N) model_versions (parent_version)

ai_settings (1) ──< (N) ai_settings_history
system_settings (1) ──< (N) system_settings_history

batch_jobs (1) ──< (N) notifications (related_batch_job_id)
batch_jobs (1) ──< (N) export_jobs (source_id)
```

---

## ✅ Обновленное резюме схемы БД

### Всего таблиц: 22

**Основные таблицы:**
1. ✅ `users` - Пользователи (веб + Telegram) - **telegram_id присутствует**
2. ✅ `companies` - Компании
3. ✅ `documents` - Документы и результаты анализа
4. ✅ `document_labels` - Разметка для обучения

**ML таблицы:**
5. ✅ `model_versions` - Версии ML моделей
6. ✅ `training_data` - Данные для обучения
7. ✅ `bank_templates` - Шаблоны банков

**Настройки:**
8. ✅ `ai_settings` - Настройки AI
9. ✅ `ai_settings_history` - История изменений настроек AI
10. ✅ `rate_limiting_settings` - Настройки rate limiting
11. ✅ `batch_processing_settings` - Настройки batch processing
12. ✅ `system_settings` - Общие настройки системы
13. ✅ `system_settings_history` - История системных настроек

**Обработка:**
14. ✅ `batch_jobs` - Задачи массовой обработки
15. ✅ `export_jobs` - Задачи экспорта

**Аутентификация:**
16. ✅ `api_keys` - API ключи
17. ✅ `refresh_tokens` - Refresh токены
18. ✅ `user_sessions` - Активные сессии (опционально)

**Уведомления и логи:**
19. ✅ `notifications` - Уведомления пользователей
20. ✅ `audit_logs` - Audit логи
21. ✅ `system_logs` - Системные логи (опционально)

**Хранилище:**
22. ✅ `file_storage` - Дедупликация файлов (опционально)

**Дополнительно:**
23. ✅ `rate_limit_logs` - Логи rate limiting (опционально, для аналитики)

---

## 🎯 Ключевые улучшения

### Добавлено:

1. ✅ **telegram_id** - присутствует в таблице `users` с индексом
2. ✅ **История настроек** - таблицы `ai_settings_history` и `system_settings_history`
3. ✅ **Уведомления** - таблица `notifications` для хранения уведомлений
4. ✅ **Экспорты** - таблица `export_jobs` для истории экспортов
5. ✅ **Дедупликация файлов** - таблица `file_storage` (опционально)
6. ✅ **Сессии** - таблица `user_sessions` (опционально)
7. ✅ **Soft delete** - рекомендации по добавлению `deleted_at`
8. ✅ **Полнотекстовый поиск** - индексы для поиска по тексту
9. ✅ **Партиционирование** - рекомендации для больших таблиц
10. ✅ **Материализованные представления** - для статистики
11. ✅ **Функции** - для часто используемых операций
12. ✅ **Дополнительные индексы** - для производительности
13. ✅ **Дополнительные ограничения** - для безопасности
14. ✅ **Представления (Views)** - для упрощения запросов

---

**Схема БД максимально детально проработана и готова к реализации!**
