#!/bin/bash
# scripts/check_structure.sh

echo "=== Проверка структуры проекта ==="

# Проверка основных папок
required_dirs=("src" "tests" "data" "docs" "frontend")
for dir in "${required_dirs[@]}"; do
    if [ -d "$dir" ]; then
        echo "✅ $dir существует"
    else
        echo "❌ $dir отсутствует"
    fi
done

# Проверка ключевых файлов
required_files=("requirements.txt" "pyproject.toml" "README.md" ".gitignore")
for file in "${required_files[@]}"; do
    if [ -f "$file" ]; then
        echo "✅ $file существует"
    else
        echo "❌ $file отсутствует"
    fi
done

# Проверка Python версии
python_version=$(python3 --version 2>&1 | awk '{print $2}')
echo "Python версия: $python_version"

# Проверка Node.js версии
if command -v node &> /dev/null; then
    node_version=$(node --version)
    echo "Node.js версия: $node_version"
else
    echo "❌ Node.js не установлен"
fi
