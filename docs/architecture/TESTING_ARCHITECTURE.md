# TESTING_ARCHITECTURE.md - Архитектура тестирования

**Дата:** 2025-12-14  
**Статус:** Концептуальное проектирование

---

## 🎯 Цель документа

Определить стратегию тестирования системы PDF Check Auth: типы тестов, инструменты, покрытие кода, процессы тестирования и CI/CD интеграцию.

---

## 📋 Общие принципы тестирования

### 1. **Пирамида тестирования**
```
        /\
       /  \      E2E тесты (мало)
      /____\     
     /      \    Интеграционные тесты (средне)
    /________\   
   /          \  Unit тесты (много)
  /____________\
```

### 2. **Принципы:**
- ✅ **Автоматизация** - все тесты должны быть автоматизированы
- ✅ **Изоляция** - тесты не должны зависеть друг от друга
- ✅ **Детерминированность** - тесты должны давать одинаковый результат
- ✅ **Быстрота** - unit тесты должны выполняться быстро
- ✅ **Покрытие** - минимум 80% покрытия кода
- ✅ **Читаемость** - тесты должны быть понятными и самодокументируемыми

### 3. **Структура тестов:**
```
tests/
├── unit/              # Unit тесты
│   ├── api/
│   ├── services/
│   ├── ml/
│   ├── parsers/
│   └── utils/
├── integration/       # Интеграционные тесты
│   ├── api/
│   ├── db/
│   ├── ml/
│   └── bot/
├── e2e/               # End-to-end тесты
│   ├── workflows/
│   └── scenarios/
├── performance/       # Тесты производительности
│   ├── load/
│   └── stress/
├── security/          # Тесты безопасности
│   ├── auth/
│   └── vulnerabilities/
└── fixtures/          # Тестовые данные и фикстуры
    ├── pdfs/
    ├── images/
    └── data/
```

---

## 🔬 Типы тестов

### 1. Unit тесты (70% всех тестов)

**Цель:** Тестирование отдельных функций и классов в изоляции.

**Области покрытия:**
- ✅ Все функции в `src/services/`
- ✅ Все утилиты в `src/utils/`
- ✅ Парсеры в `src/parsers/`
- ✅ ML компоненты (с моками моделей)
- ✅ Валидаторы и форматтеры
- ✅ Бизнес-логика

**Примеры:**
```python
# tests/unit/services/test_document_service.py
def test_extract_document_metadata():
    """Тест извлечения метаданных из PDF"""
    pass

def test_validate_document_format():
    """Тест валидации формата документа"""
    pass

# tests/unit/parsers/test_pdf_parser.py
def test_extract_text_from_pdf():
    """Тест извлечения текста из PDF"""
    pass

def test_detect_bank_from_content():
    """Тест определения банка по содержимому"""
    pass

# tests/unit/ml/test_ml_model.py
@patch('src.ml.models.load_model')
def test_predict_authenticity(mock_load):
    """Тест предсказания подлинности с моком модели"""
    pass
```

**Инструменты:**
- `pytest` - основной фреймворк
- `pytest-mock` - моки
- `pytest-cov` - покрытие кода
- `faker` - генерация тестовых данных

---

### 2. Интеграционные тесты (20% всех тестов)

**Цель:** Тестирование взаимодействия между компонентами.

**Области покрытия:**
- ✅ API endpoints с реальной БД
- ✅ Интеграция ML моделей с парсерами
- ✅ Интеграция Telegram бота с API
- ✅ Интеграция Celery задач с сервисами
- ✅ Интеграция Redis кэширования
- ✅ Интеграция файлового хранилища

**Примеры:**
```python
# tests/integration/api/test_documents_api.py
@pytest.mark.integration
async def test_upload_and_process_document(client, db_session):
    """Тест загрузки и обработки документа через API"""
    # Загрузка файла
    # Проверка сохранения в БД
    # Проверка запуска обработки
    pass

@pytest.mark.integration
async def test_get_document_with_results(client, db_session, test_document):
    """Тест получения документа с результатами анализа"""
    pass

# tests/integration/ml/test_ml_pipeline.py
@pytest.mark.integration
@pytest.mark.ml
async def test_full_ml_pipeline(test_pdf_file):
    """Тест полного ML пайплайна"""
    # Валидация -> Парсинг -> ML анализ -> Результаты
    pass

# tests/integration/bot/test_bot_api_integration.py
@pytest.mark.integration
@pytest.mark.bot
async def test_bot_upload_document(mock_bot, test_user):
    """Тест загрузки документа через бота"""
    pass
```

**Инструменты:**
- `pytest-asyncio` - асинхронные тесты
- `httpx` - HTTP клиент для тестирования API
- `testcontainers` или `pytest-postgresql` - тестовая БД
- `fakeredis` - тестовый Redis

---

### 3. End-to-End тесты (5% всех тестов)

**Цель:** Тестирование полных пользовательских сценариев.

**Сценарии:**
- ✅ Регистрация пользователя → Загрузка документа → Получение результатов
- ✅ Связывание Telegram аккаунта → Загрузка через бота → Синхронизация с веб
- ✅ Настройка AI параметров → Переобучение модели → Проверка улучшений
- ✅ Batch обработка документов → Мониторинг прогресса → Экспорт результатов

**Примеры:**
```python
# tests/e2e/workflows/test_user_workflow.py
@pytest.mark.e2e
async def test_complete_user_workflow():
    """Полный workflow пользователя"""
    # 1. Регистрация
    # 2. Загрузка документа
    # 3. Ожидание обработки
    # 4. Просмотр результатов
    # 5. Экспорт результатов
    pass

# tests/e2e/scenarios/test_telegram_integration.py
@pytest.mark.e2e
@pytest.mark.bot
async def test_telegram_web_integration():
    """Интеграция Telegram и веб-платформы"""
    # 1. Регистрация через веб
    # 2. Связывание с ботом
    # 3. Загрузка через бота
    # 4. Проверка синхронизации в веб
    pass
```

**Инструменты:**
- `pytest` + `httpx` для API
- `python-telegram-bot` тестовые утилиты для бота
- `playwright` или `selenium` для фронтенда (опционально)

---

### 4. Тесты производительности (3% всех тестов)

**Цель:** Проверка производительности системы под нагрузкой.

**Метрики:**
- ✅ Время обработки документа
- ✅ Пропускная способность API
- ✅ Время отклика БД
- ✅ Использование памяти ML моделями
- ✅ Время инференса моделей

**Примеры:**
```python
# tests/performance/load/test_api_load.py
@pytest.mark.performance
@pytest.mark.load
def test_api_concurrent_requests():
    """Тест API под нагрузкой"""
    # 100 одновременных запросов
    # Проверка времени отклика
    pass

# tests/performance/stress/test_ml_inference.py
@pytest.mark.performance
@pytest.mark.stress
def test_ml_model_inference_time():
    """Тест времени инференса ML модели"""
    # Замер времени на 1000 документах
    pass

# tests/performance/load/test_document_processing.py
@pytest.mark.performance
@pytest.mark.load
async def test_batch_processing_performance():
    """Тест производительности batch обработки"""
    # Обработка 100 документов
    # Проверка времени и использования ресурсов
    pass
```

**Инструменты:**
- `pytest-benchmark` - бенчмарки
- `locust` - нагрузочное тестирование
- `memory_profiler` - профилирование памяти

---

### 5. Тесты безопасности (2% всех тестов)

**Цель:** Проверка безопасности системы.

**Области:**
- ✅ Аутентификация и авторизация
- ✅ Rate limiting
- ✅ Валидация входных данных
- ✅ SQL injection защита
- ✅ XSS защита
- ✅ CSRF защита
- ✅ Защита файловых загрузок

**Примеры:**
```python
# tests/security/auth/test_authentication.py
@pytest.mark.security
def test_jwt_token_validation():
    """Тест валидации JWT токенов"""
    pass

@pytest.mark.security
def test_password_hashing():
    """Тест хеширования паролей"""
    pass

# tests/security/vulnerabilities/test_sql_injection.py
@pytest.mark.security
async def test_sql_injection_protection(client):
    """Тест защиты от SQL injection"""
    # Попытка SQL injection через параметры
    pass

# tests/security/test_rate_limiting.py
@pytest.mark.security
async def test_rate_limiting_enforcement(client, test_user):
    """Тест применения rate limiting"""
    # Превышение лимита запросов
    pass

# tests/security/test_file_upload_security.py
@pytest.mark.security
async def test_malicious_file_upload(client):
    """Тест защиты от вредоносных файлов"""
    # Попытка загрузки вредоносного файла
    pass
```

**Инструменты:**
- `pytest` + кастомные проверки
- `bandit` - статический анализ безопасности
- `safety` - проверка уязвимостей зависимостей

---

## 🛠️ Инструменты тестирования

### Основные инструменты:

1. **pytest** - основной фреймворк тестирования
   ```ini
   [tool:pytest]
   testpaths = tests
   python_files = test_*.py
   python_classes = Test*
   python_functions = test_*
   addopts = 
       --verbose
       --tb=short
       --strict-markers
       --cov=src
       --cov-report=html:htmlcov
       --cov-report=term-missing
       --cov-report=xml:coverage.xml
       --cov-fail-under=80
   markers =
       unit: Unit tests
       integration: Integration tests
       e2e: End-to-end tests
       performance: Performance tests
       security: Security tests
       slow: Slow running tests
       ml: Machine learning tests
       bot: Telegram bot tests
       api: API endpoint tests
       db: Database tests
   ```

2. **pytest-asyncio** - для асинхронных тестов
3. **pytest-mock** - для моков
4. **pytest-cov** - для покрытия кода
5. **httpx** - HTTP клиент для тестирования API
6. **faker** - генерация тестовых данных
7. **pytest-benchmark** - бенчмарки производительности
8. **testcontainers** или **pytest-postgresql** - тестовая БД
9. **fakeredis** - тестовый Redis

### Дополнительные инструменты:

- **bandit** - статический анализ безопасности
- **safety** - проверка уязвимостей зависимостей
- **mypy** - статическая проверка типов
- **black** - форматирование кода
- **ruff** - линтинг

---

## 📊 Покрытие кода

### Целевое покрытие:
- ✅ **Общее покрытие:** минимум 80%
- ✅ **Критичные компоненты:** минимум 90%
  - API endpoints
  - Бизнес-логика сервисов
  - ML inference
  - Парсеры
  - Валидаторы

### Исключения из покрытия:
- ❌ Миграции БД (Alembic)
- ❌ Конфигурационные файлы
- ❌ CLI скрипты (опционально)
- ❌ Код инициализации (если простой)

### Отчеты о покрытии:
- HTML отчет: `htmlcov/index.html`
- XML отчет: `coverage.xml` (для CI/CD)
- Терминальный вывод при запуске тестов

---

## 🧪 Тестовые данные и фикстуры

### Структура фикстур:

```
tests/
└── fixtures/
    ├── pdfs/              # Тестовые PDF файлы
    │   ├── valid/
    │   │   ├── sberbank_sample.pdf
    │   │   ├── vtb_sample.pdf
    │   │   └── tinkoff_sample.pdf
    │   └── invalid/
    │       ├── corrupted.pdf
    │       └── empty.pdf
    ├── images/            # Тестовые изображения
    │   ├── check_samples/
    │   └── heatmaps/
    ├── data/              # JSON/CSV тестовые данные
    │   ├── documents.json
    │   ├── users.json
    │   └── companies.json
    └── conftest.py        # Общие фикстуры pytest
```

### Примеры фикстур:

```python
# tests/fixtures/conftest.py
import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

@pytest.fixture
async def client(app):
    """HTTP клиент для тестирования API"""
    async with AsyncClient(app=app, base_url="http://test") as ac:
        yield ac

@pytest.fixture
async def db_session():
    """Сессия БД для тестов"""
    # Создание тестовой БД
    # Выполнение миграций
    # Возврат сессии
    yield session
    # Очистка после теста

@pytest.fixture
def test_user():
    """Тестовый пользователь"""
    return {
        "id": 1,
        "email": "test@example.com",
        "role": "user"
    }

@pytest.fixture
def test_pdf_file(tmp_path):
    """Тестовый PDF файл"""
    pdf_path = tmp_path / "test.pdf"
    # Создание тестового PDF
    return pdf_path

@pytest.fixture
def mock_ml_model():
    """Мок ML модели"""
    with patch('src.ml.models.load_model') as mock:
        mock.return_value = MockModel()
        yield mock
```

---

## 🔄 Процессы тестирования

### 1. Локальное тестирование

**Запуск всех тестов:**
```bash
pytest
```

**Запуск по типам:**
```bash
# Только unit тесты
pytest -m unit

# Только интеграционные тесты
pytest -m integration

# Только тесты производительности
pytest -m performance

# Только тесты безопасности
pytest -m security

# Исключить медленные тесты
pytest -m "not slow"
```

**Запуск с покрытием:**
```bash
pytest --cov=src --cov-report=html
```

**Запуск конкретного файла:**
```bash
pytest tests/unit/services/test_document_service.py
```

**Запуск конкретного теста:**
```bash
pytest tests/unit/services/test_document_service.py::test_extract_document_metadata
```

### 2. CI/CD интеграция

**GitHub Actions workflow:**

```yaml
# .github/workflows/tests.yml
name: Tests

on:
  push:
    branches: [ main, develop ]
  pull_request:
    branches: [ main, develop ]

jobs:
  test:
    runs-on: ubuntu-latest
    
    services:
      postgres:
        image: postgres:14
        env:
          POSTGRES_PASSWORD: postgres
          POSTGRES_DB: test_db
        options: >-
          --health-cmd pg_isready
          --health-interval 10s
          --health-timeout 5s
          --health-retries 5
      
      redis:
        image: redis:7
        options: >-
          --health-cmd "redis-cli ping"
          --health-interval 10s
          --health-timeout 5s
          --health-retries 5
    
    steps:
      - uses: actions/checkout@v3
      
      - name: Set up Python
        uses: actions/setup-python@v4
        with:
          python-version: '3.11'
      
      - name: Install dependencies
        run: |
          pip install -r requirements.txt
          pip install -r requirements-dev.txt
      
      - name: Run unit tests
        run: |
          pytest -m unit --cov=src --cov-report=xml
      
      - name: Run integration tests
        run: |
          pytest -m integration
        env:
          DATABASE_URL: postgresql://postgres:postgres@localhost/test_db
          REDIS_URL: redis://localhost:6379
      
      - name: Run security tests
        run: |
          pytest -m security
          bandit -r src
          safety check
      
      - name: Upload coverage
        uses: codecov/codecov-action@v3
        with:
          file: ./coverage.xml
```

### 3. Pre-commit хуки

**Настройка pre-commit:**

```yaml
# .pre-commit-config.yaml
repos:
  - repo: https://github.com/pre-commit/pre-commit-hooks
    rev: v4.4.0
    hooks:
      - id: trailing-whitespace
      - id: end-of-file-fixer
      - id: check-yaml
      - id: check-added-large-files
      - id: check-json
      - id: check-toml
  
  - repo: https://github.com/psf/black
    rev: 23.3.0
    hooks:
      - id: black
  
  - repo: https://github.com/charliermarsh/ruff-pre-commit
    rev: v0.0.275
    hooks:
      - id: ruff
  
  - repo: https://github.com/pre-commit/mirrors-mypy
    rev: v1.3.0
    hooks:
      - id: mypy
        additional_dependencies: [types-all]
  
  - repo: local
    hooks:
      - id: pytest
        name: pytest
        entry: pytest -m "not slow"
        language: system
        pass_filenames: false
        always_run: true
```

---

## 📝 Тестирование специфичных компонентов

### 1. Тестирование ML компонентов

**Особенности:**
- Использование моков для тяжелых моделей
- Тестирование на небольших датасетах
- Проверка форматов входных/выходных данных
- Тестирование предобработки данных

**Примеры:**
```python
# tests/unit/ml/test_ml_model.py
@pytest.mark.ml
@patch('src.ml.models.load_model')
def test_ml_model_prediction(mock_load_model):
    """Тест предсказания ML модели"""
    # Мок модели
    mock_model = Mock()
    mock_model.predict.return_value = {
        "authenticity": 0.95,
        "confidence": 0.92
    }
    mock_load_model.return_value = mock_model
    
    # Тест
    result = predict_authenticity(test_image)
    assert result["authenticity"] == 0.95

@pytest.mark.ml
def test_image_preprocessing():
    """Тест предобработки изображения"""
    # Проверка нормализации, ресайза и т.д.
    pass

@pytest.mark.integration
@pytest.mark.ml
async def test_ml_pipeline_integration(test_pdf_file):
    """Интеграционный тест ML пайплайна"""
    # Полный цикл: PDF -> Изображение -> ML -> Результаты
    pass
```

### 2. Тестирование API endpoints

**Особенности:**
- Тестирование всех HTTP методов
- Проверка статус кодов
- Валидация ответов (Pydantic схемы)
- Тестирование аутентификации и авторизации
- Тестирование rate limiting

**Примеры:**
```python
# tests/integration/api/test_documents_api.py
@pytest.mark.api
@pytest.mark.integration
async def test_upload_document(client, auth_headers):
    """Тест загрузки документа"""
    with open("tests/fixtures/pdfs/valid/sberbank_sample.pdf", "rb") as f:
        response = await client.post(
            "/api/v1/documents/upload",
            files={"file": f},
            headers=auth_headers
        )
    assert response.status_code == 201
    assert "document_id" in response.json()

@pytest.mark.api
async def test_get_document_unauthorized(client):
    """Тест доступа без авторизации"""
    response = await client.get("/api/v1/documents/1")
    assert response.status_code == 401

@pytest.mark.api
async def test_rate_limiting(client, auth_headers):
    """Тест rate limiting"""
    # 21 запрос (лимит 20)
    for i in range(21):
        response = await client.get(
            "/api/v1/documents",
            headers=auth_headers
        )
    assert response.status_code == 429
```

### 3. Тестирование Telegram бота

**Особенности:**
- Мокирование Telegram API
- Тестирование команд бота
- Тестирование обработчиков сообщений
- Тестирование интеграции с веб-платформой

**Примеры:**
```python
# tests/integration/bot/test_bot_commands.py
@pytest.mark.bot
@pytest.mark.integration
async def test_start_command(mock_bot, mock_update):
    """Тест команды /start"""
    handler = CommandHandler("start", start_command)
    await handler.handle_update(mock_update, mock_bot)
    # Проверка ответа бота
    assert mock_bot.send_message.called

@pytest.mark.bot
async def test_link_account_command(mock_bot, mock_update, test_user):
    """Тест команды /link"""
    # Генерация кода связывания
    # Проверка связывания аккаунта
    pass

@pytest.mark.bot
async def test_document_upload_handler(mock_bot, mock_update):
    """Тест обработки загрузки документа"""
    # Симуляция загрузки документа
    # Проверка обработки и ответа
    pass
```

### 4. Тестирование парсеров

**Особенности:**
- Тестирование на реальных PDF файлах
- Проверка извлечения всех полей
- Тестирование обработки ошибок
- Тестирование определения банка

**Примеры:**
```python
# tests/unit/parsers/test_pdf_parser.py
def test_extract_text_from_pdf():
    """Тест извлечения текста из PDF"""
    parser = PDFParser()
    text = parser.extract_text("tests/fixtures/pdfs/valid/sberbank_sample.pdf")
    assert len(text) > 0
    assert "Сбербанк" in text or "SBERBANK" in text

def test_detect_bank():
    """Тест определения банка"""
    parser = PDFParser()
    bank = parser.detect_bank("tests/fixtures/pdfs/valid/sberbank_sample.pdf")
    assert bank == "sberbank"

def test_extract_structured_data():
    """Тест извлечения структурированных данных"""
    parser = PDFParser()
    data = parser.extract_structured_data("tests/fixtures/pdfs/valid/sberbank_sample.pdf")
    assert "amount" in data
    assert "date" in data
    assert "recipient" in data
```

---

## 🚨 Обработка ошибок в тестах

### Стратегия:

1. **Ожидаемые ошибки** - тестируем явно:
   ```python
   def test_invalid_file_format():
       with pytest.raises(ValueError, match="Invalid file format"):
           process_document("invalid.txt")
   ```

2. **Неожиданные ошибки** - проверяем логирование:
   ```python
   def test_error_logging(caplog):
       process_document("corrupted.pdf")
       assert "ERROR" in caplog.text
   ```

3. **Исключения в async функциях**:
   ```python
   async def test_async_error():
       with pytest.raises(ValueError):
           await async_process_document("invalid.pdf")
   ```

---

## 📈 Метрики и отчеты

### Метрики качества тестов:

1. **Покрытие кода** - минимум 80%
2. **Количество тестов** - отслеживание роста
3. **Время выполнения** - оптимизация медленных тестов
4. **Стабильность** - процент успешных прогонов
5. **Соотношение типов тестов** - соблюдение пирамиды

### Отчеты:

1. **HTML отчет покрытия** - `htmlcov/index.html`
2. **JUnit XML** - для CI/CD интеграции
3. **JSON отчет** - для анализа метрик
4. **Терминальный вывод** - при локальном запуске

---

## ✅ Чеклист тестирования

### Перед коммитом:
- [ ] Все unit тесты проходят
- [ ] Покрытие кода не уменьшилось
- [ ] Новый код покрыт тестами
- [ ] Линтеры проходят (black, ruff, mypy)
- [ ] Безопасность проверена (bandit, safety)

### Перед релизом:
- [ ] Все тесты проходят (unit + integration + e2e)
- [ ] Тесты производительности в норме
- [ ] Тесты безопасности проходят
- [ ] Покрытие кода >= 80%
- [ ] Документация обновлена

---

## 🔍 Отладка тестов

### Полезные команды:

```bash
# Подробный вывод
pytest -v

# Очень подробный вывод
pytest -vv

# Остановка на первой ошибке
pytest -x

# Показать print statements
pytest -s

# Запуск только упавших тестов
pytest --lf

# Запуск с отладчиком
pytest --pdb

# Запуск конкретного теста с отладчиком
pytest tests/unit/services/test_document_service.py::test_extract_document_metadata --pdb
```

### Полезные фикстуры для отладки:

```python
@pytest.fixture(autouse=True)
def debug_logging(caplog):
    """Автоматическое логирование для отладки"""
    yield
    if caplog.records:
        print("\n=== LOGS ===")
        for record in caplog.records:
            print(f"{record.levelname}: {record.message}")
```

---

## 📚 Дополнительные ресурсы

### Документация:
- [pytest документация](https://docs.pytest.org/)
- [pytest-asyncio](https://pytest-asyncio.readthedocs.io/)
- [httpx тестирование](https://www.python-httpx.org/async/#testing)

### Best practices:
- Тесты должны быть быстрыми и изолированными
- Использовать фикстуры для переиспользования кода
- Именовать тесты понятно: `test_<что_тестируем>_<ожидаемый_результат>`
- Один тест = одна проверка (желательно)
- Использовать параметризацию для похожих тестов

---

## ✅ Резюме

### Стратегия тестирования:
- ✅ **Пирамида тестирования** - 70% unit, 20% integration, 5% e2e, 3% performance, 2% security
- ✅ **Автоматизация** - все тесты автоматизированы
- ✅ **Покрытие** - минимум 80% кода
- ✅ **CI/CD** - автоматический запуск тестов
- ✅ **Инструменты** - pytest, httpx, testcontainers, fakeredis

### Типы тестов:
- ✅ Unit тесты - изолированное тестирование компонентов
- ✅ Интеграционные тесты - тестирование взаимодействий
- ✅ E2E тесты - полные пользовательские сценарии
- ✅ Тесты производительности - нагрузочное тестирование
- ✅ Тесты безопасности - проверка защищенности

### Процессы:
- ✅ Локальное тестирование перед коммитом
- ✅ Автоматический запуск в CI/CD
- ✅ Pre-commit хуки для быстрой проверки
- ✅ Отчеты о покрытии и метриках

---

**Следующий шаг:** После завершения проектирования - реализация тестовой инфраструктуры и написание первых тестов.
