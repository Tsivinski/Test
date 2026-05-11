# ARCHITECTURE.md - Улучшенная архитектура PDF Check Auth

**Версия:** 2.0  
**Дата:** 2025-12-14

---

## 🎯 Обзор архитектуры

PDF Check Auth построен на **модульной архитектуре** с использованием современных технологий. Система спроектирована для масштабируемости, надежности и высокой производительности.

**Ключевые принципы:**
- Модульность и разделение ответственности
- Асинхронная обработка для лучшей производительности
- Объяснимость решений (XAI)
- Оптимизированный ML inference
- Множественные OCR движки с fallback

---

## 🏗️ Архитектурные слои

### 1. API Layer (FastAPI)
**Назначение:** Точка входа для всех запросов

**Компоненты:**
- REST API endpoints
- WebSocket для real-time обновлений
- Автоматическая документация (OpenAPI/Swagger)
- Валидация запросов (Pydantic)

**Технологии:**
- FastAPI
- Pydantic для валидации
- WebSocket для real-time

---

### 2. Service Layer
**Назначение:** Бизнес-логика системы

**Сервисы:**
- `DocumentService` - управление документами
- `OCRService` - распознавание текста (множественные движки)
- `MLService` - ML предсказания (оптимизированный)
- `BankDetectionService` - определение банка
- `VerdictService` - формирование вердиктов
- `XAIService` - объяснение решений
- `NotificationService` - уведомления

---

### 3. ML Layer
**Назначение:** Машинное обучение и анализ

**Компоненты:**
- `models/` - ML модели (PyTorch, ONNX)
- `training/` - обучение моделей
- `inference/` - оптимизированный inference
- `xai/` - Explainable AI (SHAP, LIME)

**Оптимизации:**
- ONNX Runtime для быстрого inference
- Batch processing
- Model caching
- Quantization

---

### 4. Parser Layer
**Назначение:** Извлечение данных из документов

**Компоненты:**
- PDF парсер (PyMuPDF, pikepdf)
- OCR движки (Tesseract, EasyOCR, PaddleOCR)
- Feature extractor
- Image preprocessor

---

### 5. Data Layer
**Назначение:** Хранение данных

**Компоненты:**
- PostgreSQL (метаданные)
- Локальное хранилище (файлы)
- Redis (кэш и очереди)

---

## 🔄 Поток обработки документа

```
1. Client → API Gateway (FastAPI)
   ↓
2. Document Ingestion
   ├─ Валидация файла
   ├─ Сохранение в хранилище
   └─ Создание задачи обработки
   ↓
3. Parallel Processing (async)
   ├─ OCR Service → Extract Text (multi-engine)
   ├─ Parser Service → Extract Metadata
   └─ Bank Detection Service → Detect Bank
   ↓
4. Feature Extraction
   ├─ Текстовые признаки
   ├─ Метаданные
   ├─ Визуальные признаки
   └─ Структурные признаки
   ↓
5. ML Inference (optimized)
   ├─ Authenticity Model (ONNX)
   ├─ Vision Model (ONNX)
   └─ Multitask Model (ONNX)
   ↓
6. XAI Service
   ├─ SHAP values
   ├─ Feature importance
   └─ Visualizations
   ↓
7. Verdict Service
   ├─ Generate verdicts (100+ checks)
   ├─ Categorize (Critical, High, Medium, Low)
   └─ Prioritize
   ↓
8. Ensemble Service
   ├─ Combine predictions
   ├─ Calibrate probabilities
   └─ Final decision
   ↓
9. Save Results
   ├─ PostgreSQL (metadata)
   └─ Storage (files)
   ↓
10. Notification Service
    ├─ Telegram Bot
    └─ WebSocket (real-time)
```

---

## 📦 Структура проекта

```
pdf-check-auth/
├── src/
│   ├── api/                    # FastAPI приложение
│   │   ├── main.py            # Точка входа
│   │   ├── routes/            # API endpoints
│   │   │   ├── documents.py
│   │   │   ├── checks.py
│   │   │   ├── ml.py
│   │   │   └── analytics.py
│   │   └── middleware/        # Middleware
│   │       ├── auth.py
│   │       ├── logging.py
│   │       └── errors.py
│   │
│   ├── core/                  # Ядро системы
│   │   ├── config.py         # Конфигурация
│   │   ├── database.py       # Подключение к БД
│   │   ├── security.py       # Безопасность
│   │   └── exceptions.py     # Исключения
│   │
│   ├── services/             # Бизнес-логика
│   │   ├── document_service.py
│   │   ├── ocr_service.py    # Multi-OCR
│   │   ├── ml_service.py     # ML inference
│   │   ├── bank_detection_service.py
│   │   ├── verdict_service.py
│   │   ├── xai_service.py    # Explainable AI
│   │   └── notification_service.py
│   │
│   ├── ml/                   # ML компоненты
│   │   ├── models/           # Модели
│   │   │   ├── authenticity_model.py
│   │   │   ├── vision_model.py
│   │   │   └── multitask_model.py
│   │   ├── training/         # Обучение
│   │   │   ├── trainer.py
│   │   │   └── data_loader.py
│   │   ├── inference/        # Предсказания
│   │   │   ├── onnx_inference.py
│   │   │   └── batch_processor.py
│   │   └── xai/             # Explainable AI
│   │       ├── shap_explainer.py
│   │       ├── lime_explainer.py
│   │       └── visualizer.py
│   │
│   ├── parsers/             # Парсеры
│   │   ├── pdf_parser.py    # PyMuPDF
│   │   ├── ocr_engines.py   # Multi-OCR
│   │   ├── feature_extractor.py
│   │   └── image_preprocessor.py
│   │
│   ├── bot/                 # Telegram бот
│   │   ├── handlers/
│   │   └── keyboards/
│   │
│   └── utils/               # Утилиты
│       ├── validators.py
│       ├── formatters.py
│       └── helpers.py
│
├── tests/                   # Тесты
│   ├── unit/
│   └── integration/
│
├── data/                    # Данные
│   ├── uploads/            # Загруженные файлы
│   ├── models/             # ML модели
│   └── templates/          # Шаблоны банков
│
├── scripts/                # Скрипты
├── docs/                   # Документация
└── config/                 # Конфигурационные файлы
```

---

## 🔧 Технологический стек

### Backend
- **FastAPI** - современный async веб-фреймворк
- **Python 3.10+** - основной язык
- **Pydantic** - валидация данных
- **SQLAlchemy 2.0** - ORM
- **Alembic** - миграции БД

### Machine Learning
- **PyTorch** - фреймворк для ML
- **ONNX Runtime** - оптимизированный inference
- **MLflow** - управление моделями
- **SHAP/LIME** - объяснимость AI
- **Captum** - объяснение нейронных сетей

### OCR
- **Tesseract** - основной OCR
- **EasyOCR** - fallback OCR
- **PaddleOCR** - для русского языка

### PDF Processing
- **PyMuPDF** - парсинг PDF
- **pikepdf** - анализ структуры

### Image Processing
- **OpenCV** - обработка изображений
- **Pillow** - базовые операции
- **scikit-image** - продвинутые алгоритмы

### Database
- **PostgreSQL** - основная БД
- **asyncpg** - async драйвер
- **Redis** - кэш и очереди

### Async Tasks
- **Celery** - фоновые задачи
- **Redis** - message broker
- **asyncio** - async I/O

### Monitoring
- **Prometheus** - метрики
- **Grafana** - визуализация
- **structlog** - структурированное логирование

---

## 🚀 Ключевые улучшения

### 1. FastAPI вместо Flask
- ✅ Async/await поддержка
- ✅ Автоматическая документация
- ✅ Лучшая производительность (2-3x)
- ✅ WebSocket из коробки

### 2. Множественные OCR движки
- ✅ Повышенная надежность
- ✅ Лучшее качество распознавания
- ✅ Fallback при ошибках

### 3. XAI интеграция
- ✅ Объяснение решений
- ✅ Визуализация важности признаков
- ✅ Прозрачность для пользователей

### 4. Оптимизированный ML inference
- ✅ ONNX Runtime (3x быстрее)
- ✅ Batch processing
- ✅ Model caching

### 5. Улучшенная архитектура
- ✅ Модульность
- ✅ Разделение ответственности
- ✅ Легкость тестирования
- ✅ Масштабируемость

---

## 📊 Производительность

### Ожидаемые метрики:
- **Время обработки документа**: <1 секунда (95-й перцентиль)
- **Throughput**: >500 документов/минуту
- **ML Inference**: <50ms (ONNX Runtime)
- **OCR**: <200ms (multi-engine)
- **API Latency**: <100ms (p95)

---

## 🔐 Безопасность

- JWT аутентификация
- RBAC авторизация
- Валидация всех входных данных
- Защита от SQL injection
- Rate limiting
- Шифрование чувствительных данных

---

**Версия:** 2.0  
**Последнее обновление:** 2025-12-14
