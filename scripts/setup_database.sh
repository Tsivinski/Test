#!/bin/bash
# scripts/setup_database.sh

echo "=== Настройка базы данных ==="
echo "Выберите вариант:"
echo "1) PostgreSQL (рекомендуется)"
echo "2) SQLite (для быстрого старта)"
read -p "Ваш выбор (1/2): " choice

case $choice in
    1)
        if ! command -v psql &> /dev/null; then
            echo "❌ PostgreSQL не установлен"
            exit 1
        fi
        read -p "Имя базы данных [pdf_check_auth]: " db_name
        db_name=${db_name:-pdf_check_auth}
        read -p "Имя пользователя [pdf_user]: " db_user
        db_user=${db_user:-pdf_user}
        read -sp "Пароль: " db_password
        echo
        sudo -u postgres psql <<EOF
CREATE DATABASE $db_name;
CREATE USER $db_user WITH PASSWORD '$db_password';
GRANT ALL PRIVILEGES ON DATABASE $db_name TO $db_user;
\q
EOF
        if [ -f ".env" ]; then
            sed -i.bak "s|DATABASE_URL=.*|DATABASE_URL=postgresql+asyncpg://$db_user:$db_password@localhost:5432/$db_name|" .env
            echo "✅ PostgreSQL настроен"
        fi
        ;;
    2)
        if [ -f ".env" ]; then
            sed -i.bak "s|DATABASE_URL=.*|DATABASE_URL=sqlite+aiosqlite:///./app.db|" .env
            echo "✅ SQLite настроен"
        fi
        ;;
    *)
        echo "❌ Неверный выбор"
        exit 1
        ;;
esac
