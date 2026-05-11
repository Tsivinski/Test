# STAGE_1_DATABASE.md - Этап 1: База данных и модели

**Дата создания:** 2025-12-14  
**Статус:** Детальный план реализации  
**Приоритет:** Критично

---

## Цель этапа

Создать полную схему базы данных, все таблицы, модели SQLAlchemy, миграции Alembic, триггеры, индексы и утилиты для работы с БД согласно архитектурной документации.

---

## Обзор задач

- **Задача 1.1:** Настройка Alembic
- **Задача 1.2:** Создание базовых таблиц (users, companies)
- **Задача 1.3:** Создание таблицы documents
- **Задача 1.4:** Создание таблиц для ML (model_versions, training_data, document_labels)
- **Задача 1.5:** Создание таблиц настроек (ai_settings, system_settings, rate_limiting_settings, batch_processing_settings)
- **Задача 1.6:** Создание таблиц для аутентификации (api_keys, refresh_tokens, user_sessions)
- **Задача 1.7:** Создание таблиц для batch processing (batch_jobs)
- **Задача 1.8:** Создание таблиц для уведомлений и экспорта (notifications, export_jobs)
- **Задача 1.9:** Создание таблицы bank_templates
- **Задача 1.10:** Создание таблиц для аудита (audit_logs, system_logs)
- **Задача 1.11:** Создание таблиц истории (ai_settings_history, system_settings_history)
- **Задача 1.12:** Создание таблицы file_storage (опционально)
- **Задача 1.13:** Создание триггеров и функций БД
- **Задача 1.14:** Создание индексов для производительности
- **Задача 1.15:** Создание базовых утилит для работы с БД

**Общее время:** ~30-35 часов

---


## Задача 1.1: Настройка Alembic

### Цель
Настроить Alembic для управления миграциями базы данных.

### Детальные шаги

#### 1. Установка Alembic

```bash
cd backend
pip install alembic
```

**Проверка:**
```bash
alembic --version
```

#### 2. Инициализация Alembic

```bash
alembic init alembic
```

**Результат:** Создастся структура:
```
alembic/
├── versions/
├── env.py
├── script.py.mako
└── alembic.ini
```

#### 3. Настройка alembic.ini

Отредактировать `alembic.ini` - настроить логирование. URL базы данных будет переопределен в env.py из переменных окружения.

#### 4. Настройка alembic/env.py

Создать/отредактировать `alembic/env.py`:

```python
from logging.config import fileConfig
from sqlalchemy import engine_from_config, pool
from alembic import context
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from src.db.database import Base
from src.models import *

config = context.config
database_url = os.getenv("DATABASE_URL", "sqlite:///./test.db")
config.set_main_option("sqlalchemy.url", database_url)

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata

def run_migrations_offline():
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()

def run_migrations_online():
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )
    with connectable.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()

if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
```

#### 5. Создание базовой миграции

```bash
alembic revision -m "initial_schema"
```

### Критерии готовности

- [ ] Alembic установлен
- [ ] Структура `alembic/` создана
- [ ] `alembic.ini` настроен
- [ ] `alembic/env.py` настроен с импортом моделей
- [ ] Базовая миграция создана

### Возможные проблемы

**Проблема:** Ошибка импорта моделей в `env.py`  
**Решение:** Убедиться, что путь к проекту добавлен в `sys.path` и все модели импортированы.

---

## Задача 1.2: Создание базовых таблиц (users, companies)

### Цель
Создать SQLAlchemy модели и миграции для таблиц `users` и `companies`.

### Детальные шаги

#### 1. Создание модели Company

Создать файл `backend/src/models/company.py` согласно схеме из `DATABASE_SCHEMA.md`:
- Все поля из схемы (name, description, contact_email, inn, ogrn, settings, etc.)
- Relationships с User
- Индексы

#### 2. Создание модели User

Создать файл `backend/src/models/user.py` согласно схеме:
- Все поля (email, password_hash, telegram_id, role, company_id, etc.)
- CHECK constraint для email или telegram_id
- Relationships с Company, Document, ApiKey, RefreshToken, UserSession

#### 3. Обновление __init__.py

```python
from src.models.user import User
from src.models.company import Company

__all__ = ["User", "Company"]
```

#### 4. Создание и применение миграции

```bash
alembic revision --autogenerate -m "add_users_and_companies_tables"
alembic upgrade head
```

#### 5. Тестирование

Создать тесты для проверки создания записей.

### Критерии готовности

- [ ] Модели `User` и `Company` созданы
- [ ] Все поля согласно схеме добавлены
- [ ] Миграция применена
- [ ] Тесты проходят

---

## Задача 1.3: Создание таблицы documents

### Цель
Создать SQLAlchemy модель и миграцию для таблицы `documents`.

### Детальные шаги

#### 1. Создание модели Document

Создать файл `backend/src/models/document.py`:
- Все поля согласно схеме
- Enums для ProcessingStatus и AuthenticityStatus
- JSONB поля для metadata_extracted, extracted_data, authenticity_details
- Relationships с User, Company, BatchJob, BankTemplate, DocumentLabel

#### 2. Создание миграции с GIN индексами

```bash
alembic revision --autogenerate -m "add_documents_table"
```

В миграции добавить GIN индексы для JSONB полей.

#### 3. Применение миграции

```bash
alembic upgrade head
```

### Критерии готовности

- [ ] Модель `Document` создана
- [ ] GIN индексы для JSONB созданы
- [ ] Миграция применена

---

## Задача 1.4: Создание таблиц для ML

### Цель
Создать модели и миграции для таблиц, связанных с машинным обучением.

### Детальные шаги

#### 1. Создание моделей

Создать файлы:
- `backend/src/models/model_version.py` - ModelVersion с ModelType enum
- `backend/src/models/document_label.py` - DocumentLabel
- `backend/src/models/training_data.py` - TrainingData

#### 2. Создание и применение миграции

```bash
alembic revision --autogenerate -m "add_ml_tables"
alembic upgrade head
```

### Критерии готовности

- [ ] Все модели ML созданы
- [ ] Миграция применена

---

## Задача 1.5: Создание таблиц настроек

### Цель
Создать модели и миграции для таблиц настроек системы.

### Детальные шаги

#### 1. Создание моделей

Создать файлы:
- `backend/src/models/ai_settings.py` - AiSettings
- `backend/src/models/system_settings.py` - SystemSettings
- `backend/src/models/rate_limiting_settings.py` - RateLimitingSettings
- `backend/src/models/batch_processing_settings.py` - BatchProcessingSettings

#### 2. Создание миграции с начальными данными

Создать отдельную миграцию для начальных настроек по умолчанию.

#### 3. Применение миграций

```bash
alembic revision --autogenerate -m "add_settings_tables"
alembic revision -m "init_settings_data"
alembic upgrade head
```

### Критерии готовности

- [ ] Все модели настроек созданы
- [ ] Начальные данные загружены

---

## Задача 1.6: Создание таблиц для аутентификации

### Цель
Создать модели и миграции для таблиц аутентификации.

### Детальные шаги

#### 1. Создание моделей

Создать файлы согласно схеме:
- `backend/src/models/api_key.py` - ApiKey
- `backend/src/models/refresh_token.py` - RefreshToken
- `backend/src/models/user_session.py` - UserSession

#### 2. Обновление модели User

Добавить relationships для новых моделей.

#### 3. Создание и применение миграции

```bash
alembic revision --autogenerate -m "add_auth_tables"
alembic upgrade head
```

### Критерии готовности

- [ ] Все модели аутентификации созданы
- [ ] Миграция применена

---

## Задача 1.7: Создание таблиц для batch processing

### Цель
Создать модель и миграцию для таблицы `batch_jobs`.

### Детальные шаги

#### 1. Создание модели BatchJob

Создать файл `backend/src/models/batch_job.py` с BatchJobStatus enum.

#### 2. Создание и применение миграции

```bash
alembic revision --autogenerate -m "add_batch_jobs_table"
alembic upgrade head
```

### Критерии готовности

- [ ] Модель `BatchJob` создана
- [ ] Миграция применена

---

## Задача 1.8: Создание таблиц для уведомлений и экспорта

### Цель
Создать модели и миграции для таблиц `notifications` и `export_jobs`.

### Детальные шаги

#### 1. Создание моделей

Создать файлы:
- `backend/src/models/notification.py` - Notification с NotificationType enum
- `backend/src/models/export_job.py` - ExportJob с ExportFormat и ExportJobStatus enums

#### 2. Создание и применение миграции

```bash
alembic revision --autogenerate -m "add_notifications_and_export_jobs_tables"
alembic upgrade head
```

### Критерии готовности

- [ ] Модели созданы
- [ ] Миграция применена

---

## Задача 1.9: Создание таблицы bank_templates

### Цель
Создать модель и миграцию для таблицы `bank_templates`.

### Детальные шаги

#### 1. Создание модели BankTemplate

Создать файл `backend/src/models/bank_template.py` согласно схеме.

#### 2. Создание и применение миграции

```bash
alembic revision --autogenerate -m "add_bank_templates_table"
alembic upgrade head
```

### Критерии готовности

- [ ] Модель `BankTemplate` создана
- [ ] Миграция применена

---

## Задача 1.10: Создание таблиц для аудита

### Цель
Создать модели и миграции для таблиц `audit_logs` и `system_logs`.

### Детальные шаги

#### 1. Создание моделей

Создать файлы:
- `backend/src/models/audit_log.py` - AuditLog с AuditAction enum
- `backend/src/models/system_log.py` - SystemLog с LogLevel enum

#### 2. Создание и применение миграции

```bash
alembic revision --autogenerate -m "add_audit_and_system_logs_tables"
alembic upgrade head
```

### Критерии готовности

- [ ] Модели созданы
- [ ] Миграция применена

---

## Задача 1.11: Создание таблиц истории

### Цель
Создать модели и миграции для таблиц истории изменений настроек.

### Детальные шаги

#### 1. Создание моделей

Создать файлы:
- `backend/src/models/ai_settings_history.py` - AiSettingsHistory
- `backend/src/models/system_settings_history.py` - SystemSettingsHistory

#### 2. Обновление моделей настроек

Добавить relationships для history.

#### 3. Создание и применение миграции

```bash
alembic revision --autogenerate -m "add_settings_history_tables"
alembic upgrade head
```

### Критерии готовности

- [ ] Модели истории созданы
- [ ] Миграция применена

---

## Задача 1.12: Создание таблицы file_storage (опционально)

### Цель
Создать модель и миграцию для таблицы `file_storage` - дедупликации файлов.

### Детальные шаги

#### 1. Создание модели FileStorage

Создать файл `backend/src/models/file_storage.py` согласно схеме.

#### 2. Создание и применение миграции

```bash
alembic revision --autogenerate -m "add_file_storage_table"
alembic upgrade head
```

### Критерии готовности

- [ ] Модель `FileStorage` создана
- [ ] Миграция применена

---

## Задача 1.13: Создание триггеров и функций БД

### Цель
Создать триггеры и функции PostgreSQL для автоматического обновления `updated_at` и проверки консистентности данных.

### Детальные шаги

#### 1. Создание миграции для триггеров

Создать миграцию `backend/alembic/versions/XXX_add_triggers.py`:
- Функция `update_updated_at_column()` для автоматического обновления updated_at
- Триггеры для всех таблиц с `updated_at`
- Функция `check_document_company_consistency()` для проверки консистентности
- Триггер проверки консистентности для documents

#### 2. Применение миграции

```bash
alembic upgrade head
```

### Критерии готовности

- [ ] Функция `update_updated_at_column()` создана
- [ ] Триггеры для всех таблиц созданы
- [ ] Функция `check_document_company_consistency()` создана
- [ ] Тесты проходят

---

## Задача 1.14: Создание индексов для производительности

### Цель
Создать все необходимые индексы для оптимизации запросов к БД.

### Детальные шаги

#### 1. Создание миграции для индексов

Создать миграцию со всеми индексами согласно `DATABASE_SCHEMA.md`:
- Индексы для всех таблиц
- GIN индексы для JSONB полей
- Композитные индексы для частых запросов

#### 2. Применение миграции

```bash
alembic revision -m "add_indexes"
alembic upgrade head
```

#### 3. Проверка индексов

```sql
SELECT tablename, indexname, indexdef 
FROM pg_indexes 
WHERE schemaname = 'public'
ORDER BY tablename, indexname;
```

### Критерии готовности

- [ ] Все индексы созданы согласно схеме
- [ ] GIN индексы для JSONB созданы
- [ ] Композитные индексы созданы

---

## Задача 1.15: Создание базовых утилит для работы с БД

### Цель
Создать базовые утилиты для подключения к БД, управления сессиями и CRUD операций.

### Детальные шаги

#### 1. Создание database.py

Создать файл `backend/src/db/database.py` с:
- Подключением к БД (engine)
- SessionLocal
- Base
- Функцией `get_db()` для FastAPI

#### 2. Создание session.py

Создать файл `backend/src/db/session.py` с базовым CRUD классом `CRUDBase`.

#### 3. Создание __init__.py

Создать файл `backend/src/db/__init__.py` с экспортом всех утилит.

### Критерии готовности

- [ ] `database.py` создан
- [ ] `session.py` создан
- [ ] `get_db()` функция работает
- [ ] Тесты проходят

---

## Итоговая проверка этапа 1

### Чеклист готовности

- [ ] Задача 1.1: Alembic настроен
- [ ] Задача 1.2: Таблицы users и companies созданы
- [ ] Задача 1.3: Таблица documents создана
- [ ] Задача 1.4: Таблицы для ML созданы
- [ ] Задача 1.5: Таблицы настроек созданы
- [ ] Задача 1.6: Таблицы для аутентификации созданы
- [ ] Задача 1.7: Таблица batch_jobs создана
- [ ] Задача 1.8: Таблицы notifications и export_jobs созданы
- [ ] Задача 1.9: Таблица bank_templates создана
- [ ] Задача 1.10: Таблицы для аудита созданы
- [ ] Задача 1.11: Таблицы истории созданы
- [ ] Задача 1.12: Таблица file_storage создана
- [ ] Задача 1.13: Триггеры и функции созданы
- [ ] Задача 1.14: Все индексы созданы
- [ ] Задача 1.15: Базовые утилиты для БД созданы

### Проверка схемы БД

```bash
# Проверить все таблицы
alembic current

# Просмотреть структуру БД
psql -d your_database -c "\dt"

# Проверить индексы
psql -d your_database -c "\di"
```

### Тестирование

```bash
# Запустить все тесты
pytest backend/tests/ -v

# Запустить тесты моделей
pytest backend/tests/test_models.py -v
```

---

**Этап 1 завершен! ✅**

Все таблицы, модели, миграции, триггеры, индексы и утилиты созданы. База данных готова к использованию.

**Следующий этап:** Этап 2 - Аутентификация и авторизация
