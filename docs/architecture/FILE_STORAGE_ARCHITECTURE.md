# FILE_STORAGE_ARCHITECTURE.md - Архитектура хранения файлов

**Дата:** 2025-12-14  
**Статус:** Детальное проектирование

---

## 🎯 Цель документа

Определить полную архитектуру хранения файлов в системе PDF Check Auth: структуру директорий, именование файлов, стратегию дедупликации, управление временными файлами, экспортами и моделями.

---

## 📁 Общая структура хранилища

### Базовая структура:

```
storage/
├── documents/          # Документы пользователей (основное хранилище)
├── exports/            # Экспортированные файлы
├── models/             # ML модели
├── temp/               # Временные файлы
├── cache/              # Кэш файлов
└── quarantine/         # Карантин (подозрительные файлы)
```

---

## 📄 1. Хранение документов (documents/)

### Структура директорий:

```
storage/documents/
└── {company_id}/
    └── {user_id}/
        └── {document_id}/
            ├── original.pdf                    # Оригинальный файл
            ├── metadata.json                   # Метаданные документа
            ├── pages/                          # Страницы документа
            │   ├── page_001.png                # Оригинальная страница
            │   ├── page_001_processed.png      # Обработанная страница
            │   ├── page_002.png
            │   └── page_002_processed.png
            ├── analysis/                       # Результаты анализа
            │   ├── visual_analysis.json        # Визуальный анализ
            │   ├── metadata_analysis.json      # Анализ метаданных
            │   ├── extraction_results.json     # Извлеченные данные
            │   └── authenticity_assessment.json # Оценка подлинности
            ├── visualizations/                 # Визуализации
            │   ├── page_001_heatmap.png        # Heatmap аномалий
            │   ├── page_001_attention.png      # Attention map
            │   ├── page_001_gradcam.png       # GradCAM визуализация
            │   ├── page_001_shap.png           # SHAP визуализация
            │   └── explainability.json         # Данные для explainability панели
            └── ocr/                            # OCR результаты
                ├── tesseract.json              # Результаты Tesseract
                ├── easyocr.json                # Результаты EasyOCR
                ├── paddleocr.json              # Результаты PaddleOCR
                └── combined.json               # Объединенные результаты
```

### Именование файлов:

**Оригинальный файл:**
- Формат: `{original_filename}_{document_id}.pdf`
- Пример: `check_20250115_143025_doc_12345.pdf`
- Правила:
  - Сохраняем оригинальное имя файла (sanitized)
  - Добавляем `document_id` для уникальности
  - Максимальная длина имени: 255 символов
  - Заменяем недопустимые символы на `_`

**Страницы:**
- Формат: `page_{page_number:03d}.png`
- Пример: `page_001.png`, `page_002.png`
- Обработанные: `page_{page_number:03d}_processed.png`

**Визуализации:**
- Heatmap: `page_{page_number:03d}_heatmap.png`
- Attention: `page_{page_number:03d}_attention.png`
- GradCAM: `page_{page_number:03d}_gradcam.png`
- SHAP: `page_{page_number:03d}_shap.png`

**JSON файлы:**
- Метаданные: `metadata.json`
- Анализ: `{analysis_type}_analysis.json`
- OCR: `{ocr_engine}.json`

### Связь с БД:

**Таблица `documents`:**
- `file_path` → `storage/documents/{company_id}/{user_id}/{document_id}/original.pdf`
- `file_hash` → SHA-256 хеш файла (для дедупликации)
- `file_size` → Размер файла в байтах

**Пример:**
```sql
INSERT INTO documents (
    document_id, user_id, company_id,
    filename, original_filename, file_path, file_size, file_hash
) VALUES (
    'doc_12345',
    1,
    1,
    'check_20250115_143025_doc_12345.pdf',
    'check.pdf',
    'storage/documents/1/1/doc_12345/original.pdf',
    1024000,
    'a1b2c3d4e5f6...'  -- SHA-256 hash
);
```

---

## 🔄 2. Дедупликация файлов

### Стратегия: Гибридный подход с таблицей `file_storage`

**Принцип работы:**

1. **При загрузке файла:**
   - Вычисляем SHA-256 хеш файла
   - Проверяем наличие в таблице `file_storage`
   - Если файл существует:
     - Увеличиваем `reference_count`
     - Создаем симлинк в директории пользователя
     - Сохраняем путь к оригиналу в БД
   - Если файл новый:
     - Сохраняем в `storage/documents/{company_id}/{user_id}/{document_id}/`
     - Создаем запись в `file_storage`
     - `reference_count = 1`

2. **При удалении документа:**
   - Уменьшаем `reference_count` в `file_storage`
   - Если `reference_count = 0`:
     - Удаляем физический файл
     - Удаляем запись из `file_storage`

### Структура таблицы `file_storage`:

```sql
CREATE TABLE file_storage (
    id SERIAL PRIMARY KEY,
    file_hash VARCHAR(64) NOT NULL UNIQUE,  -- SHA-256
    file_path TEXT NOT NULL UNIQUE,          -- Путь к оригинальному файлу
    file_size BIGINT NOT NULL,
    mime_type VARCHAR(100) DEFAULT 'application/pdf',
    reference_count INTEGER DEFAULT 0,
    first_seen_at TIMESTAMP NOT NULL DEFAULT NOW(),
    last_used_at TIMESTAMP,
    is_quarantined BOOLEAN DEFAULT false,
    quarantine_reason TEXT,
    metadata JSONB,
    created_at TIMESTAMP NOT NULL DEFAULT NOW(),
    updated_at TIMESTAMP NOT NULL DEFAULT NOW()
);
```

### Алгоритм дедупликации:

```python
# Псевдокод
def upload_document(file, user_id, company_id, document_id):
    # 1. Вычисляем хеш
    file_hash = sha256(file.read())
    
    # 2. Проверяем существование
    existing_file = db.query(file_storage).filter(
        file_storage.file_hash == file_hash
    ).first()
    
    if existing_file:
        # Файл уже существует - используем дедупликацию
        existing_file.reference_count += 1
        existing_file.last_used_at = NOW()
        
        # Создаем симлинк
        user_dir = f"storage/documents/{company_id}/{user_id}/{document_id}/"
        symlink_path = f"{user_dir}original.pdf"
        os.symlink(existing_file.file_path, symlink_path)
        
        # Сохраняем в documents
        document.file_path = symlink_path
        document.file_hash = file_hash
        document.file_size = existing_file.file_size
        
    else:
        # Новый файл - сохраняем
        user_dir = f"storage/documents/{company_id}/{user_id}/{document_id}/"
        os.makedirs(user_dir, exist_ok=True)
        
        file_path = f"{user_dir}{sanitize_filename(file.filename)}_{document_id}.pdf"
        file.save(file_path)
        
        # Создаем запись в file_storage
        file_storage.create(
            file_hash=file_hash,
            file_path=file_path,
            file_size=file.size,
            reference_count=1
        )
        
        document.file_path = file_path
        document.file_hash = file_hash
        document.file_size = file.size
```

### Преимущества:

✅ **Экономия места** - одинаковые файлы хранятся один раз  
✅ **Быстрая загрузка** - если файл уже есть, создаем только симлинк  
✅ **Отслеживание использования** - видим сколько раз использован файл  
✅ **Карантин** - можем пометить подозрительный файл для всех копий  

### Ограничения:

⚠️ **Симлинки** - требуют поддержки файловой системы  
⚠️ **Миграция** - при переносе нужно учитывать симлинки  
⚠️ **Безопасность** - нужно проверять права доступа к оригинальному файлу  

---

## ⏱️ 3. Временные файлы (temp/)

### Структура:

```
storage/temp/
└── {session_id}/
    ├── upload_{timestamp}_{random}.pdf      # Загруженные файлы
    ├── processing_{task_id}/                # Файлы в процессе обработки
    │   ├── page_001_temp.png
    │   └── intermediate_results.json
    └── export_{export_id}/                  # Временные файлы экспорта
        └── temp_data.json
```

### Стратегия управления:

**1. TTL (Time To Live):**
- Загруженные файлы: **1 час**
- Файлы обработки: **24 часа** (на случай долгой обработки)
- Файлы экспорта: **30 минут**

**2. Очистка:**
- **Автоматическая очистка** каждые 6 часов (cron job)
- Удаление файлов старше TTL
- Удаление директорий с истекшими сессиями

**3. Именование:**
- `{session_id}` - UUID сессии пользователя
- `{task_id}` - ID задачи обработки
- `{export_id}` - ID задачи экспорта

### Алгоритм очистки:

```python
# Псевдокод
def cleanup_temp_files():
    temp_dir = "storage/temp/"
    now = datetime.now()
    
    for session_dir in os.listdir(temp_dir):
        session_path = os.path.join(temp_dir, session_dir)
        
        # Проверяем время последнего изменения
        mtime = datetime.fromtimestamp(os.path.getmtime(session_path))
        age = now - mtime
        
        # Удаляем если старше TTL
        if age > timedelta(hours=24):
            shutil.rmtree(session_path)
            log.info(f"Deleted temp directory: {session_dir}")
```

### Использование:

**При загрузке:**
```python
# Сохраняем во временную директорию
temp_path = f"storage/temp/{session_id}/upload_{timestamp}_{random}.pdf"
file.save(temp_path)

# После валидации перемещаем в постоянное хранилище
final_path = f"storage/documents/{company_id}/{user_id}/{document_id}/original.pdf"
os.rename(temp_path, final_path)
```

**При обработке:**
```python
# Создаем временную директорию для задачи
task_dir = f"storage/temp/{session_id}/processing_{task_id}/"
os.makedirs(task_dir, exist_ok=True)

# Сохраняем промежуточные результаты
intermediate_file = f"{task_dir}page_001_temp.png"
save_image(intermediate_file)

# После завершения удаляем
shutil.rmtree(task_dir)
```

---

## 📤 4.1. Обработка больших файлов (Chunked Upload)

### Стратегия загрузки:

**Лимиты файлов:**
- **Максимальный размер:** 50MB (настраиваемо через `system_settings.max_file_size_mb`)
- **Порог для chunked upload:** 10MB (файлы >10MB загружаются по частям)
- **Размер чанка:** 5MB (настраиваемо)

### Процесс chunked upload:

**1. Инициализация загрузки:**

```python
# API endpoint: POST /api/v1/documents/upload/init
# Request:
{
    "filename": "large_document.pdf",
    "file_size": 35456789,  # 35MB
    "mime_type": "application/pdf",
    "chunk_size": 5242880  # 5MB
}

# Response:
{
    "upload_id": "upload_abc123",
    "chunk_size": 5242880,
    "total_chunks": 7,
    "upload_url": "/api/v1/documents/upload/chunk"
}
```

**2. Загрузка чанков:**

```python
# API endpoint: POST /api/v1/documents/upload/chunk
# Request (multipart/form-data):
{
    "upload_id": "upload_abc123",
    "chunk_number": 1,
    "total_chunks": 7,
    "chunk": <binary_data>
}

# Response:
{
    "upload_id": "upload_abc123",
    "chunk_number": 1,
    "uploaded_chunks": 1,
    "total_chunks": 7,
    "progress": 0.14
}
```

**3. Завершение загрузки:**

```python
# API endpoint: POST /api/v1/documents/upload/complete
# Request:
{
    "upload_id": "upload_abc123",
    "file_hash": "sha256_hash_of_complete_file"
}

# Response:
{
    "document_id": "doc_12345",
    "status": "uploaded",
    "file_path": "storage/documents/1/1/doc_12345/original.pdf"
}
```

### Хранение чанков во время загрузки:

**Структура:**
```
storage/temp/
└── {session_id}/
    └── uploads/
        └── {upload_id}/
            ├── chunk_001.bin
            ├── chunk_002.bin
            ├── chunk_003.bin
            └── metadata.json
```

**Метаданные (metadata.json):**
```json
{
    "upload_id": "upload_abc123",
    "filename": "large_document.pdf",
    "file_size": 35456789,
    "chunk_size": 5242880,
    "total_chunks": 7,
    "uploaded_chunks": [1, 2, 3],
    "created_at": "2025-01-15T10:00:00Z",
    "expires_at": "2025-01-15T11:00:00Z"
}
```

### Алгоритм объединения чанков:

```python
# Псевдокод
def complete_upload(upload_id, file_hash):
    """
    Объединяет чанки в один файл
    """
    upload_dir = f"storage/temp/{session_id}/uploads/{upload_id}/"
    
    # Загружаем метаданные
    with open(f"{upload_dir}metadata.json") as f:
        metadata = json.load(f)
    
    # Проверяем, что все чанки загружены
    if len(metadata["uploaded_chunks"]) != metadata["total_chunks"]:
        raise ValueError("Not all chunks uploaded")
    
    # Объединяем чанки
    final_file_path = f"{upload_dir}complete_file.pdf"
    with open(final_file_path, "wb") as outfile:
        for chunk_num in range(1, metadata["total_chunks"] + 1):
            chunk_path = f"{upload_dir}chunk_{chunk_num:03d}.bin"
            with open(chunk_path, "rb") as chunk_file:
                outfile.write(chunk_file.read())
    
    # Проверяем хеш файла
    calculated_hash = calculate_sha256(final_file_path)
    if calculated_hash != file_hash:
        raise ValueError("File hash mismatch")
    
    # Перемещаем в постоянное хранилище
    document_id = generate_document_id()
    final_path = f"storage/documents/{company_id}/{user_id}/{document_id}/original.pdf"
    os.makedirs(os.path.dirname(final_path), exist_ok=True)
    os.rename(final_file_path, final_path)
    
    # Удаляем временные файлы
    shutil.rmtree(upload_dir)
    
    return document_id, final_path
```

### Очистка незавершенных загрузок:

**TTL для чанков:** 1 час

**Алгоритм:**
```python
# Псевдокод
def cleanup_incomplete_uploads():
    """
    Удаляет незавершенные загрузки старше TTL
    """
    temp_dir = "storage/temp/"
    now = datetime.now()
    
    for session_dir in os.listdir(temp_dir):
        uploads_dir = os.path.join(temp_dir, session_dir, "uploads")
        if not os.path.exists(uploads_dir):
            continue
        
        for upload_id in os.listdir(uploads_dir):
            upload_path = os.path.join(uploads_dir, upload_id)
            metadata_path = os.path.join(upload_path, "metadata.json")
            
            if os.path.exists(metadata_path):
                with open(metadata_path) as f:
                    metadata = json.load(f)
                
                expires_at = datetime.fromisoformat(metadata["expires_at"])
                if now > expires_at:
                    shutil.rmtree(upload_path)
                    log.info(f"Deleted incomplete upload: {upload_id}")
```

---

## 📤 4. Экспорты (exports/)

### Структура:

```
storage/exports/
└── {user_id}/
    ├── {export_id}_document_{document_id}_{timestamp}.pdf
    ├── {export_id}_statistics_{timestamp}.xlsx
    ├── {export_id}_batch_{batch_id}_{timestamp}.json
    └── {export_id}_results_{timestamp}.csv
```

### Именование файлов:

**Формат:** `{export_id}_{type}_{source_id}_{timestamp}.{format}`

**Примеры:**
- `export_12345_document_doc_67890_20250115_143025.pdf`
- `export_12346_statistics_20250115_143030.xlsx`
- `export_12347_batch_batch_123_20250115_143035.json`
- `export_12348_results_20250115_143040.csv`

### Стратегия хранения:

**1. TTL:**
- **7 дней** по умолчанию
- Настраиваемо через `system_settings`
- Админы могут изменить TTL для конкретного экспорта

**2. Очистка:**
- **Автоматическая очистка** каждый день в 3:00 AM
- Удаление файлов старше TTL
- Обновление `expires_at` в таблице `export_jobs`

**3. Связь с БД:**

**Таблица `export_jobs`:**
```sql
CREATE TABLE export_jobs (
    id SERIAL PRIMARY KEY,
    export_id VARCHAR(50) UNIQUE NOT NULL,
    user_id INTEGER NOT NULL REFERENCES users(id),
    export_type VARCHAR(50) NOT NULL,
    export_format VARCHAR(20) NOT NULL,
    file_path TEXT,  -- Путь к экспортированному файлу
    file_size BIGINT,
    expires_at TIMESTAMP,  -- Срок действия файла
    download_count INTEGER DEFAULT 0,
    created_at TIMESTAMP NOT NULL DEFAULT NOW()
);
```

**Пример:**
```sql
INSERT INTO export_jobs (
    export_id, user_id, export_type, export_format,
    file_path, file_size, expires_at
) VALUES (
    'export_12345',
    1,
    'document_result',
    'pdf',
    'storage/exports/1/export_12345_document_doc_67890_20250115_143025.pdf',
    2048000,
    NOW() + INTERVAL '7 days'
);
```

### Алгоритм очистки:

```python
# Псевдокод
def cleanup_expired_exports():
    # Находим истекшие экспорты
    expired_exports = db.query(export_jobs).filter(
        export_jobs.expires_at < NOW()
    ).all()
    
    for export in expired_exports:
        # Удаляем файл
        if os.path.exists(export.file_path):
            os.remove(export.file_path)
        
        # Обновляем статус
        export.status = 'expired'
        export.file_path = None
        
        log.info(f"Expired export deleted: {export.export_id}")
```

### Доступ к файлам:

**API endpoint:**
```
GET /api/v1/exports/{export_id}/download
```

**Проверки:**
- Файл существует
- Не истек срок действия
- Пользователь имеет доступ (создатель или админ)

---

## 🤖 5. ML модели (models/)

### Структура:

```
storage/models/
├── vision_ai/
│   ├── v1.0.0/
│   │   ├── model.pt                    # PyTorch модель
│   │   ├── model.onnx                  # ONNX модель (опционально)
│   │   ├── metadata.json               # Метаданные модели
│   │   ├── config.yaml                 # Конфигурация
│   │   └── metrics.json                # Метрики обучения
│   ├── v1.1.0/
│   │   └── ...
│   └── current -> v1.1.0/              # Симлинк на текущую версию
├── extraction/
│   ├── v1.0.0/
│   │   ├── model.pt
│   │   ├── tokenizer.json
│   │   └── metadata.json
│   └── current -> v1.0.0/
├── authenticity/
│   ├── v1.0.0/
│   │   ├── model.pt
│   │   └── metadata.json
│   └── current -> v1.0.0/
└── ensemble/
    ├── v1.0.0/
    │   ├── config.json                 # Конфигурация ансамбля
    │   └── weights.json                 # Веса моделей
    └── current -> v1.0.0/
```

### Именование:

**Формат:** `v{major}.{minor}.{patch}/`

**Примеры:**
- `v1.0.0/` - первая версия
- `v1.1.0/` - минорное обновление
- `v2.0.0/` - мажорное обновление

### Версионирование:

**Связь с таблицей `model_versions`:**
```sql
CREATE TABLE model_versions (
    id SERIAL PRIMARY KEY,
    model_type VARCHAR(50) NOT NULL,  -- vision_ai, extraction, authenticity, ensemble
    version VARCHAR(20) NOT NULL,     -- v1.0.0
    model_path TEXT NOT NULL,         -- storage/models/{type}/{version}/
    is_active BOOLEAN DEFAULT false,
    performance_metrics JSONB,
    training_data_hash VARCHAR(64),   -- Хеш данных обучения
    created_at TIMESTAMP NOT NULL DEFAULT NOW(),
    UNIQUE(model_type, version)
);
```

**Пример:**
```sql
INSERT INTO model_versions (
    model_type, version, model_path, is_active, performance_metrics
) VALUES (
    'vision_ai',
    'v1.0.0',
    'storage/models/vision_ai/v1.0.0/',
    true,
    '{"accuracy": 0.95, "f1_score": 0.93}'::jsonb
);
```

### Стратегия хранения:

**1. Версии:**
- Храним все версии моделей (для отката)
- Текущая версия указывается через `is_active = true`
- Симлинк `current` указывает на активную версию

**2. Очистка:**
- **Не удаляем старые версии** автоматически
- Админы могут удалить старые версии вручную
- Рекомендуется хранить последние 5 версий

**3. Метаданные модели:**

**Формат `metadata.json`:**
```json
{
    "model_type": "vision_ai",
    "version": "v1.0.0",
    "architecture": "EfficientNet-B4",
    "training_date": "2025-01-15T10:00:00Z",
    "training_samples": 10000,
    "validation_samples": 2000,
    "performance_metrics": {
        "accuracy": 0.95,
        "f1_score": 0.93,
        "precision": 0.94,
        "recall": 0.92
    },
    "training_config": {
        "batch_size": 32,
        "learning_rate": 0.001,
        "epochs": 50
    },
    "dependencies": {
        "pytorch": "2.0.0",
        "torchvision": "0.15.0"
    }
}
```

**4. Загрузка модели:**

```python
# Псевдокод
def load_model(model_type, version=None):
    if version is None:
        # Загружаем активную версию
        model_version = db.query(model_versions).filter(
            model_versions.model_type == model_type,
            model_versions.is_active == true
        ).first()
    else:
        # Загружаем конкретную версию
        model_version = db.query(model_versions).filter(
            model_versions.model_type == model_type,
            model_versions.version == version
        ).first()
    
    model_path = os.path.join(model_version.model_path, "model.pt")
    model = torch.load(model_path)
    
    return model, model_version
```

---

## 🗄️ 6. Кэш (cache/)

### Структура:

```
storage/cache/
├── ocr/
│   └── {file_hash}/
│       └── {ocr_engine}_results.json
├── thumbnails/
│   └── {document_id}/
│       └── thumbnail_{size}.png
└── processed_images/
    └── {image_hash}/
        └── processed_{config_hash}.png
```

### Стратегия кэширования:

**1. OCR результаты:**
- Кэшируем результаты OCR по хешу файла
- TTL: **30 дней**
- Формат: `{ocr_engine}_results.json`

**2. Миниатюры:**
- Кэшируем миниатюры документов
- Размеры: 150x150, 300x300, 600x600
- TTL: **7 дней**

**3. Обработанные изображения:**
- Кэшируем обработанные изображения
- Ключ: хеш изображения + хеш конфигурации обработки
- TTL: **14 дней**

### Очистка кэша:

**Автоматическая очистка:**
- Каждый день в 4:00 AM
- Удаление файлов старше TTL
- Очистка по LRU (Least Recently Used) если место заканчивается

---

## 🚨 7. Карантин (quarantine/)

### Структура:

```
storage/quarantine/
└── {file_hash}/
    ├── file.pdf                        # Подозрительный файл
    ├── reason.json                     # Причина карантина
    └── analysis.json                   # Результаты анализа
```

### Стратегия:

**1. Помещение в карантин:**
- Автоматически при обнаружении подозрительного файла
- Вручную администратором
- При обнаружении вируса (если используется антивирус)

**2. Хранение:**
- Файлы в карантине не удаляются автоматически
- Требуется ручное решение администратора
- Максимальный срок: **90 дней**

**3. Связь с БД:**

**Таблица `file_storage`:**
```sql
-- Помечаем файл в карантин
UPDATE file_storage
SET is_quarantined = true,
    quarantine_reason = 'Suspicious metadata detected'
WHERE file_hash = '...';
```

---

## 🔒 8. Безопасность и права доступа

### Права доступа к файлам:

**1. Документы:**
- Владелец (user_id) - полный доступ
- Компания (company_id) - чтение (если настроено)
- Админы - полный доступ

**2. Экспорты:**
- Только создатель (user_id)
- Админы - полный доступ

**3. Модели:**
- Только админы и система

**4. Временные файлы:**
- Только создатель (session_id)

### Проверка доступа:

```python
# Псевдокод
def check_file_access(file_path, user_id, user_role):
    # Извлекаем информацию о файле из пути
    path_parts = file_path.split('/')
    
    if 'documents' in path_parts:
        company_id = int(path_parts[2])
        file_user_id = int(path_parts[3])
        
        # Проверяем права
        if user_role == 'admin':
            return True
        
        if file_user_id == user_id:
            return True
        
        # Проверяем права компании (если настроено)
        user = db.query(users).filter(users.id == user_id).first()
        if user.company_id == company_id:
            # Проверяем настройки компании
            company = db.query(companies).filter(companies.id == company_id).first()
            if company.share_documents_within_company:
                return True
        
        return False
    
    elif 'exports' in path_parts:
        export_user_id = int(path_parts[2])
        return user_id == export_user_id or user_role == 'admin'
    
    # ... другие проверки
```

---

## 📊 9. Статистика и мониторинг

### Метрики хранения:

**1. Размер хранилища:**
- Общий размер всех файлов
- Размер по типам (documents, exports, models, cache)
- Размер по компаниям/пользователям

**2. Использование:**
- Количество файлов
- Средний размер файла
- Топ пользователей по объему

**3. Дедупликация:**
- Процент дедупликации
- Экономия места
- Топ дублирующихся файлов

### API для статистики:

```
GET /api/v1/storage/stats
GET /api/v1/storage/stats/by-type
GET /api/v1/storage/stats/by-company
GET /api/v1/storage/deduplication-stats
```

---

## 🔄 10. Миграция и резервное копирование

### Резервное копирование:

**1. Документы:**
- Ежедневное резервное копирование
- Хранение последних 30 дней
- Инкрементальные бэкапы

**2. Модели:**
- Резервное копирование при создании новой версии
- Хранение всех версий

**3. Экспорты:**
- Не требуют резервного копирования (можно пересоздать)

### Миграция:

**При переносе на новый сервер:**
1. Копируем структуру директорий
2. Сохраняем симлинки (или пересоздаем)
3. Обновляем пути в БД (если изменился базовый путь)
4. Проверяем права доступа

---

## ✅ Резюме

### Структура хранения:

1. ✅ **Документы** - иерархическая структура по компаниям/пользователям
2. ✅ **Дедупликация** - гибридный подход с таблицей `file_storage`
3. ✅ **Временные файлы** - TTL 1-24 часа, автоматическая очистка
4. ✅ **Экспорты** - TTL 7 дней, автоматическая очистка
5. ✅ **Модели** - версионирование, хранение всех версий
6. ✅ **Кэш** - TTL 7-30 дней, автоматическая очистка
7. ✅ **Карантин** - хранение подозрительных файлов до 90 дней

### Ключевые особенности:

- ✅ Четкая структура директорий
- ✅ Единое именование файлов
- ✅ Дедупликация для экономии места
- ✅ Автоматическая очистка временных файлов
- ✅ Версионирование моделей
- ✅ Безопасность и контроль доступа
- ✅ Мониторинг и статистика

---

**Архитектура хранения файлов готова к реализации!**
