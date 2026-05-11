#!/bin/bash
# scripts/setup_redis.sh

echo "=== Настройка Redis ==="

if ! command -v redis-cli &> /dev/null; then
    echo "Redis не установлен"
    read -p "Продолжить без Redis? (y/n) " -n 1 -r
    echo
    if [[ ! $REPLY =~ ^[Yy]$ ]]; then
        exit 1
    fi
    if [ -f ".env" ]; then
        sed -i.bak "s/REDIS_ENABLED=True/REDIS_ENABLED=False/" .env
        echo "✅ Настроен in-memory кэш"
    fi
    exit 0
fi

if ! redis-cli ping &> /dev/null; then
    echo "Запуск Redis..."
    if [[ "$OSTYPE" == "linux-gnu"* ]]; then
        sudo systemctl start redis-server 2>/dev/null || true
    elif [[ "$OSTYPE" == "darwin"* ]]; then
        brew services start redis 2>/dev/null || true
    fi
    sleep 2
fi

if redis-cli ping 2>/dev/null | grep -q "PONG"; then
    echo "✅ Redis работает"
else
    echo "❌ Redis не отвечает"
    exit 1
fi
