#!/bin/bash
# scripts/final_check.sh

echo "=== ФИНАЛЬНАЯ ПРОВЕРКА ЭТАПА 0 ==="
echo ""

echo "1. Проверка структуры..."
[ -f "scripts/check_structure.sh" ] && ./scripts/check_structure.sh || echo "⚠️  Скрипт не найден"
echo ""

echo "2. Проверка Backend..."
if [ -d "venv" ]; then
    source venv/bin/activate
    [ -f "scripts/validate_config.py" ] && python scripts/validate_config.py || true
    [ -f "scripts/test_database.py" ] && python scripts/test_database.py || echo "⚠️  БД не настроена"
    [ -f "scripts/test_redis.py" ] && python scripts/test_redis.py || echo "⚠️  Redis не настроен"
else
    echo "⚠️  venv не найден"
fi
echo ""

echo "3. Проверка Frontend..."
if [ -d "frontend" ] && [ -f "frontend/package.json" ]; then
    cd frontend
    npm run type-check 2>/dev/null && echo "✅ Frontend проверен" || echo "⚠️  TypeScript проверка не прошла"
    cd ..
else
    echo "⚠️  Frontend не настроен"
fi
echo ""

echo "4. Проверка API endpoints..."
if [ -d "venv" ]; then
    source venv/bin/activate
    uvicorn src.api.main:app --host 0.0.0.0 --port 8000 > /tmp/uvicorn_final.log 2>&1 &
    SERVER_PID=$!
    sleep 3
    
    if kill -0 $SERVER_PID 2>/dev/null; then
        curl -s http://localhost:8000/ | grep -q "PDF Check Auth" && echo "✅ Root endpoint" || echo "❌ Root endpoint"
        curl -s http://localhost:8000/health | grep -q "healthy" && echo "✅ Health endpoint" || echo "❌ Health endpoint"
        kill $SERVER_PID 2>/dev/null
        wait $SERVER_PID 2>/dev/null
    else
        echo "❌ Сервер не запустился"
    fi
else
    echo "⚠️  venv не найден"
fi
echo ""

echo "=== ПРОВЕРКА ЗАВЕРШЕНА ==="
