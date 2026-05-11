#!/usr/bin/env bash
# Запуск API (uvicorn :8000) и CRA (npm start) для локальной разработки.
# Из корня репозитория: ./scripts/dev.sh
# Таблицы БД создаются при старте API (см. src/db/init_schema.py). В .env задайте DATABASE_URL
# (PostgreSQL или sqlite+aiosqlite:///./app.db — см. .env.example). Бот, Celery worker и API
# должны использовать тот же DATABASE_URL (один .env или явно одинаковая переменная).
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

if [[ ! -f "venv/bin/activate" ]]; then
  echo "Создайте venv в корне: python3 -m venv venv && source venv/bin/activate && pip install -r requirements.txt"
  exit 1
fi

# shellcheck source=/dev/null
source venv/bin/activate

UVICORN_PID=""
cleanup() {
  if [[ -n "${UVICORN_PID}" ]] && kill -0 "${UVICORN_PID}" 2>/dev/null; then
    kill "${UVICORN_PID}" 2>/dev/null || true
  fi
}
trap cleanup EXIT INT TERM

export DEBUG=True
export ENVIRONMENT=development
uvicorn src.api.main:app --reload --host 0.0.0.0 --port 8000 &
UVICORN_PID=$!

cd frontend
npm start
