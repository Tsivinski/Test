#!/bin/bash
# scripts/setup_backend_env.sh

echo "=== Настройка Backend окружения ==="

python_version=$(python3 --version 2>&1 | awk '{print $2}')
required_version="3.10"

if [ "$(printf '%s\n' "$required_version" "$python_version" | sort -V | head -n1)" != "$required_version" ]; then
    echo "❌ Требуется Python >= $required_version, найдено: $python_version"
    exit 1
fi

echo "✅ Python версия: $python_version"

if [ -d "venv" ]; then
    echo "⚠️  venv уже существует"
    read -p "Пересоздать? (y/n) " -n 1 -r
    echo
    if [[ $REPLY =~ ^[Yy]$ ]]; then
        rm -rf venv
        echo "✅ Старое venv удалено"
    fi
fi

if [ ! -d "venv" ]; then
    echo "Создание виртуального окружения..."
    python3 -m venv venv
    echo "✅ venv создан"
fi

source venv/bin/activate
pip install --upgrade pip setuptools wheel --quiet

echo "Проверка окружения:"
which python
python --version
pip --version

echo "✅ Backend окружение готово"
