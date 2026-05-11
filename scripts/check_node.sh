#!/bin/bash
# scripts/check_node.sh

echo "=== Проверка Node.js окружения ==="

if ! command -v node &> /dev/null; then
    echo "❌ Node.js не установлен"
    exit 1
fi

node_version=$(node --version | cut -d'v' -f2)
required_version="18.0.0"

if [ "$(printf '%s\n' "$required_version" "$node_version" | sort -V | head -n1)" != "$required_version" ]; then
    echo "❌ Требуется Node.js >= $required_version, найдено: $node_version"
    exit 1
fi

echo "✅ Node.js версия: $node_version"
echo "✅ npm версия: $(npm --version)"
