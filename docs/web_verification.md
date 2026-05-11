# Веб-версия: актуальный функционал

Документ фиксирует текущее поведение веб-клиента и его связь с backend API.

## Стек и entrypoints

- Frontend: React + TypeScript (`frontend/src`).
- Главные маршруты приложения: `frontend/src/App.tsx`.
- Backend API: FastAPI (`src/api/main.py`), префикс ` /api/v1`.

## Маршруты веб-приложения

Публичные:

- `/login`
- `/register`
- `/forgot-password`

Защищенные:

- `/` и `/dashboard` — дашборд
- `/documents` — список документов + загрузка
- `/documents/:id` — карточка документа
- `/analytics` — аналитика
- `/settings` — настройки

Админ (`requireRole="admin"`):

- `/admin/users`
- `/admin/companies`
- `/admin/models`
- `/admin/monitoring`

## Основной пользовательский поток

1. Пользователь логинится через `/api/v1/auth/login`.
2. Загружает PDF через `/api/v1/documents/upload`.
3. Проверка запускается через pipeline (авто в задачах и/или ручной trigger `/api/v1/ml/process/{document_id}`).
4. Статус и результат доступны в списке документов и в карточке.
5. Детали проверки берутся из `extraction_summary` (verdicts + evidence).

## Ключевые API для веба

Auth:

- `POST /api/v1/auth/register`
- `POST /api/v1/auth/login`
- `POST /api/v1/auth/refresh`
- `GET /api/v1/auth/me`

Документы:

- `GET /api/v1/documents`
- `GET /api/v1/documents/{document_id}`
- `DELETE /api/v1/documents/{document_id}`
- `POST /api/v1/documents/upload`

ML:

- `POST /api/v1/ml/process/{document_id}`
- `GET /api/v1/ml/processing-status/{document_id}`

Экспорт и аналитика:

- `GET /api/v1/export/...`
- `GET /api/v1/analytics/...`

## Проверка работоспособности веб-части (smoke)

1. Открыть `/login`, войти под существующим пользователем.
2. На `/documents` загрузить PDF.
3. Открыть карточку `/documents/:id` и убедиться, что есть:
   - `authenticity_status`
   - `authenticity_score`
   - `verdicts`
4. Проверить фильтры и пагинацию в списке документов.
5. Для admin проверить доступ к `/admin/*`.

## Частые причины проблем

- Неверный `REACT_APP_API_URL` или proxy.
- Backend поднят без нужных env-переменных.
- Не запущены фоновые воркеры (если ожидается async-обработка через Celery).
- Пользователь без роли `admin` открывает `/admin/*`.
