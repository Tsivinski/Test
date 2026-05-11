# PDF Check Auth

Интеллектуальная система автоматической проверки подлинности банковских PDF-чеков с использованием искусственного интеллекта и машинного обучения.

## 🚀 Быстрый старт

### Установка

```bash
# Создать виртуальное окружение
python -m venv venv
source venv/bin/activate  # Linux/Mac
# или
venv\Scripts\activate     # Windows

# Установить зависимости
pip install -r requirements.txt

# Настроить переменные окружения
cp .env.example .env
# Отредактировать .env с вашими настройками
```

Шрифт для **PDF-отчёта аналитики** (админ): в репозитории лежит `assets/fonts/DejaVuSans.ttf` (OFL). При необходимости переопределите путь через переменную окружения `ANALYTICS_REPORT_FONT_PATH` или установите пакет `fonts-dejavu` в системе/Docker.

### Запуск

```bash
# Запустить API сервер
uvicorn src.api.main:app --reload --host 0.0.0.0 --port 8000

# API будет доступен по адресу:
# http://localhost:8000
# Документация: http://localhost:8000/docs
```

## 📚 Документация

### Архитектура и проектирование

- [PROJECT_IDEA.md](docs/architecture/PROJECT_IDEA.md) - Основная идея проекта
- [ARCHITECTURE.md](docs/architecture/ARCHITECTURE.md) - Архитектура системы
- [TECHNICAL_ANALYSIS.md](docs/architecture/TECHNICAL_ANALYSIS.md) - Анализ технологий
- [AI_SYSTEM_DESIGN.md](docs/architecture/AI_SYSTEM_DESIGN.md) - Дизайн AI системы
- [API_ARCHITECTURE.md](docs/architecture/API_ARCHITECTURE.md) - Архитектура API
- [SECURITY_ARCHITECTURE.md](docs/architecture/SECURITY_ARCHITECTURE.md) - Архитектура безопасности
- [MONITORING_ARCHITECTURE.md](docs/architecture/MONITORING_ARCHITECTURE.md) - Архитектура мониторинга
- [FRONTEND_ARCHITECTURE.md](docs/architecture/FRONTEND_ARCHITECTURE.md) - Архитектура фронтенда
- [TELEGRAM_BOT_ARCHITECTURE.md](docs/architecture/TELEGRAM_BOT_ARCHITECTURE.md) - Архитектура Telegram бота
- [DEPLOYMENT_ARCHITECTURE.md](docs/architecture/DEPLOYMENT_ARCHITECTURE.md) - Архитектура развертывания
- [TESTING_ARCHITECTURE.md](docs/architecture/TESTING_ARCHITECTURE.md) - Архитектура тестирования
- [PROJECT_SUMMARY.md](docs/architecture/PROJECT_SUMMARY.md) - Резюме проекта

## 🏗️ Структура проекта

```
pdf-check-auth/
├── src/              # Исходный код
│   ├── api/         # FastAPI приложение
│   ├── core/        # Ядро системы
│   ├── services/    # Бизнес-логика
│   ├── ml/          # ML компоненты
│   ├── parsers/     # Парсеры
│   └── bot/         # Telegram бот
├── tests/           # Тесты
├── data/            # Данные
└── docs/            # Документация
```

## 🔧 Технологии

- **FastAPI** - современный async веб-фреймворк
- **PostgreSQL** - база данных
- **PyTorch** - машинное обучение
- **ONNX Runtime** - оптимизированный inference
- **Multiple OCR** - Tesseract, EasyOCR, PaddleOCR
- **XAI** - SHAP, LIME для объяснимости

## 📝 Лицензия

MIT License
