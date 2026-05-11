# PDF Check Auth

Сервис проверки подлинности банковских чеков с единым backend, веб-интерфейсом и Telegram-ботом.

## Быстрый запуск

```bash
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
```

### Backend API

```bash
uvicorn src.api.main:app --reload --host 0.0.0.0 --port 8000
```

- API: `http://localhost:8000`
- Swagger: `http://localhost:8000/docs`

### Frontend

```bash
cd frontend
npm install
npm start
```

- UI: `http://localhost:3000`
- Для dev обычно используется `REACT_APP_API_URL=/api/v1` + proxy на backend.

### Telegram bot

```bash
source venv/bin/activate
python src/bot.py
```

Боту нужен `TELEGRAM_TOKEN` в окружении/`.env`.

## Актуальная документация

- Общий индекс: `docs/README.md`
- Проверка чека (pipeline и verdicts): `docs/architecture/CHECK_VERIFICATION.md`
- Веб-версия (маршруты, API, smoke-check): `docs/web_verification.md`
- Telegram-бот (команды, доступ, интеграция): `docs/architecture/TELEGRAM_BOT_ARCHITECTURE.md`
- Обучение visual-модели и quality gate: `docs/training/VISION_RECEIPTS.md`

## Что в проекте главное

- `src/api` — FastAPI endpoints и orchestration.
- `src/verification` — единый пайплайн проверки чека.
- `frontend/src` — веб-клиент (React/TS).
- `src/bot.py` — production entrypoint Telegram-бота.
