# Frontend (React)

Веб-клиент для загрузки и проверки чеков.

## Локальный запуск

```bash
npm install
npm start
```

По умолчанию: `http://localhost:3000`.

## Ключевые маршруты

Публичные:

- `/login`
- `/register`
- `/forgot-password`

Защищенные:

- `/` и `/dashboard`
- `/documents`
- `/documents/:id`
- `/analytics`
- `/settings`

Админ:

- `/admin/users`
- `/admin/companies`
- `/admin/models`
- `/admin/monitoring`

## Интеграция с backend

- API базируется на `REACT_APP_API_URL`.
- В dev обычно используется `REACT_APP_API_URL=/api/v1` + proxy на backend `:8000`.
- Основные вызовы: auth, documents, ml process/status, analytics, export.

## Где смотреть логику

- Роутинг: `src/App.tsx`
- API-клиент: `src/services/api.ts`
- Экраны: `src/pages/*`
- Общая документация веб-части: `../docs/web_verification.md`

