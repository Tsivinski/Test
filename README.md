# Данные об авторе
Цивинский Никита Викторович

Логин: Civinskij_NV_22

Курс / семестр: 4 курс / 8 семестр

Специальность: «Искусственный интеллект»

Вид проекта: Дипломная работа

## PDF Check — интеллектуальная система проверки подлинности платежных документов

Программный комплекс для автоматизированной проверки подлинности платежных документов в формате PDF на основе анализа структуры файла, метаданных, текстового содержимого и визуальных признаков с использованием методов искусственного интеллекта. Система предназначена для выявления признаков цифровой подделки, несанкционированного редактирования и мошеннических изменений в финансовых документах.

## О проекте
Система решает задачу автоматической верификации платежных документов, объединяя несколько независимых методов анализа:

анализ внутренней структуры PDF-контейнера;
проверка метаданных документа;
гибридное извлечение текста (PDF + OCR);
визуальный анализ документа с использованием нейронных сетей;
формирование итогового вердикта на основе многоуровневой оценки рисков.

В отличие от классических решений, основанных только на правилах проверки реквизитов, система использует гибридный подход, объединяющий технологии компьютерного зрения, машинного обучения и анализа PDF-документов.

# Ключевые возможности системы
#Многоуровневая проверка документов
Одновременный анализ структуры PDF-файла, метаданных, текстового содержимого и визуальных признаков редактирования.
## Гибридное извлечение текста
Автоматическое переключение между нативным извлечением текста и OCR-распознаванием с последующим сравнением результатов для обнаружения скрытых изменений.
## Анализ метаданных
Выявление следов использования графических редакторов, инкрементальных обновлений и других признаков вмешательства в документ.
## Нейросетевой визуальный анализ
Использование сверточной нейронной сети для обнаружения графических артефактов, возникающих при редактировании платежных документов.
## Асинхронная обработка
Поддержка очередей задач на базе Celery и Redis для стабильной работы при высокой нагрузке.
## Telegram-бот и Web-интерфейс
Проверка документов через браузер или мобильное устройство с отображением результатов в удобном формате.
Сервис проверки подлинности банковских чеков: `FastAPI` backend, `React` frontend, `Telegram`-бот и фоновые задачи `Celery`.

# Установка и запуск
## Выберите способ запуска

- `Вариант A (локально)` — для разработки и отладки.
- `Вариант B (Docker Compose)` — быстрый изолированный запуск всего стека.

Оба пути полноценные, выберите только один.

## Требования

- `Git`
- `Python 3.11+`
- `Node.js 20+` и `npm 10+`
- `Tesseract OCR` (для локального запуска)
- `PostgreSQL 14+` (или `SQLite` для упрощенного локального режима)
- `Redis 6+` (для Celery)
- `Docker` + `Docker Compose v2` (если выбираете вариант B)

## 1) Скачивание проекта

```bash
git clone https://github.com/T-Nikor/PDF-check.git
cd PDF-check
```

---

## Вариант A — локальный запуск

### 2A) Настройка backend окружения

macOS/Linux:

```bash
python3 -m venv venv
source venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
cp .env.example .env
```

Windows PowerShell:

```powershell
py -m venv venv
.\venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
Copy-Item .env.example .env
```

Минимально проверьте в `.env`:

- `DATABASE_URL` (Postgres или SQLite)
- `SECRET_KEY`
- `TELEGRAM_TOKEN` (если запускаете бота)
- `REDIS_URL` (например, `redis://localhost:6379/0`)

Примеры:

- Postgres: `DATABASE_URL=postgresql+asyncpg://user:password@localhost:5432/pdf_check_auth`
- SQLite: `DATABASE_URL=sqlite+aiosqlite:///./app.db`

### 3A) Настройка frontend окружения

macOS/Linux:

```bash
cd frontend
cp .env.example .env.development
npm install
cd ..
```

Windows PowerShell:

```powershell
cd frontend
Copy-Item .env.example .env.development
npm install
cd ..
```

`frontend/.env.development`:

- `REACT_APP_API_URL=/api/v1`
- `REACT_APP_WS_URL=ws://127.0.0.1:8000`

### 4A) Порядок запуска сервисов (локально)

#### A.1 Redis (обязателен для Celery)

```bash
redis-server
```

#### A.2 Backend API

```bash
uvicorn src.api.main:app --reload --host 0.0.0.0 --port 8000
```

Если используете Postgres и миграции:

```bash
alembic upgrade head
```

#### A.3 Celery worker

```bash
celery -A src.celery_app.app worker -l info
```

#### A.4 Celery beat (периодические задачи)

```bash
celery -A src.celery_app.app beat -l info
```

#### A.5 Frontend

```bash
cd frontend
npm start
```

#### A.6 Telegram bot

```bash
python src/bot.py
```

---

## Вариант B — Docker Compose

### 2B) Подготовка

```bash
cp .env.example .env
cp frontend/.env.example frontend/.env.development
```

Проверьте `.env` перед запуском:

- `TELEGRAM_TOKEN` (если нужен бот)
- `SECRET_KEY`
- можно оставить остальные значения по умолчанию — `docker-compose.yml` задаст рабочие сервисные хосты.

### 3B) Запуск всего стека

```bash
docker compose up --build -d
```

Запускается:

- `postgres`
- `redis`
- `backend` (FastAPI)
- `frontend` (React dev server)
- `bot` (Telegram polling)
- `celery_worker`
- `celery_beat`

### 4B) Полезные команды

Логи всего стека:

```bash
docker compose logs -f
```

Логи конкретного сервиса:

```bash
docker compose logs -f backend
docker compose logs -f bot
docker compose logs -f celery_worker
```

Миграции вручную:

```bash
docker compose exec backend alembic upgrade head
```

Остановка:

```bash
docker compose down
```

Остановка с удалением томов БД/Redis:

```bash
docker compose down -v
```

---

## Проверка, что все работает

- Backend health: [http://localhost:8000/health](http://localhost:8000/health)
- Backend docs: [http://localhost:8000/docs](http://localhost:8000/docs)
- Frontend: [http://localhost:3000](http://localhost:3000)
- Бот: отправьте `/start` и загрузите PDF

Smoke checklist:

- Логин в веб-интерфейс проходит.
- Загрузка документа через UI успешна.
- Документ получает статус обработки и результат.
- На странице документа доступны вкладки анализа.
- Бот отвечает на `/start` и принимает PDF.

## Частые проблемы

- `TELEGRAM_TOKEN не задан`:
  - Укажите `TELEGRAM_TOKEN` в `.env`.
- `Connection refused` к Postgres/Redis:
  - Проверьте, что сервисы подняты (`docker compose ps` или локальные процессы).
- Frontend не видит API:
  - Проверьте `REACT_APP_API_URL` и proxy (`frontend/src/setupProxy.js`).
- Ошибки OCR:
  - Убедитесь, что установлен `tesseract` (локально) или используйте Docker-стек.
- Ошибки миграций:
  - Запустите `alembic upgrade head` из корня проекта (локально или в контейнере backend).

## Актуальная документация

- Общий индекс: `docs/README.md`
- Проверка чека (pipeline и verdicts): `docs/architecture/CHECK_VERIFICATION.md`
- Веб-версия (маршруты, API, smoke-check): `docs/web_verification.md`
- Telegram-бот (команды, доступ, интеграция): `docs/architecture/TELEGRAM_BOT_ARCHITECTURE.md`
- Обучение visual-модели и quality gate: `docs/training/VISION_RECEIPTS.md`

### Тепловые карты (explainability) после обновления формата

Overlay хранится как PNG **RGBA** (маска внимания без «запечённого» текста документа); в `explainability_data` выставляется `heatmap_overlay_version: 5` (в т.ч. синяя печать по растру, плюс логика v4). Чтобы пересчитать уже сохранённые документы, выполните полный backfill без `--incremental`:

```bash
python scripts/backfill_explainability.py
```

## Структура проекта

- `src/api` — FastAPI endpoints и orchestration.
- `src/verification` — единый пайплайн проверки чека.
- `frontend/src` — веб-клиент (React/TS).
- `src/bot.py` — entrypoint Telegram-бота.
- `src/celery_app.py` — Celery app/queues/schedule.
