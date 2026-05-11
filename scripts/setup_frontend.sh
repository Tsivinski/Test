#!/bin/bash
# scripts/setup_frontend.sh

cd frontend || exit 1

echo "=== Настройка Frontend ==="

if [ ! -f "package.json" ]; then
    echo "Инициализация нового React проекта..."
    npm create vite@latest . -- --template react-ts --yes
    echo "✅ React проект инициализирован"
else
    echo "✅ package.json существует"
fi

echo "Установка зависимостей..."
npm install

if [ -d "node_modules" ]; then
    echo "✅ Зависимости установлены"
else
    echo "❌ Ошибка установки зависимостей"
    exit 1
fi

cd ..
