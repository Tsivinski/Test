#!/bin/bash
# scripts/test_backend.sh

if [ ! -d "venv" ]; then
    echo "❌ venv не найден"
    exit 1
fi

source venv/bin/activate

echo "=== Тестирование Backend ==="

python -c "
from src.core.config import settings
from src.api.main import app
print('✅ Импорты успешны')
" || exit 1

echo "Запуск тестового сервера..."
uvicorn src.api.main:app --host 0.0.0.0 --port 8000 > /tmp/uvicorn_test.log 2>&1 &
SERVER_PID=$!
sleep 3

if ! kill -0 $SERVER_PID 2>/dev/null; then
    echo "❌ Сервер не запустился"
    cat /tmp/uvicorn_test.log
    exit 1
fi

curl -s http://localhost:8000/ | grep -q "PDF Check Auth" && echo "✅ Root endpoint" || echo "❌ Root endpoint"
curl -s http://localhost:8000/health | grep -q "healthy" && echo "✅ Health endpoint" || echo "❌ Health endpoint"

kill $SERVER_PID 2>/dev/null
wait $SERVER_PID 2>/dev/null

echo "✅ Backend тестирование завершено"
