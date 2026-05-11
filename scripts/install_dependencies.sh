#!/bin/bash
# scripts/install_dependencies.sh

if [ ! -d "venv" ]; then
    echo "❌ venv не найден. Запустите сначала scripts/setup_backend_env.sh"
    exit 1
fi

source venv/bin/activate

echo "=== Установка зависимостей ==="
pip install --upgrade pip setuptools wheel --quiet
echo "Установка из requirements.txt..."
pip install -r requirements.txt

echo ""
echo "Проверка критичных пакетов:"
critical_packages=("fastapi" "sqlalchemy" "pydantic" "torch")
for package in "${critical_packages[@]}"; do
    if python -c "import $package" 2>/dev/null; then
        version=$(python -c "import $package; print($package.__version__)" 2>/dev/null)
        echo "✅ $package: $version"
    else
        echo "❌ $package не установлен"
    fi
done

echo ""
echo "✅ Зависимости установлены"
