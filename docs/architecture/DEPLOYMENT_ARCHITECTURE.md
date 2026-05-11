# DEPLOYMENT_ARCHITECTURE.md - Архитектура развертывания

**Дата:** 2025-12-14  
**Статус:** Концептуальное проектирование

---

## 🎯 Цель документа

Определить стратегию развертывания системы PDF Check Auth: инфраструктура, процессы деплоя, CI/CD, мониторинг в production.

---

## 🏗️ Общая архитектура инфраструктуры

### Компоненты системы:

1. **Backend API** (FastAPI)
2. **Frontend** (React)
3. **Telegram Bot** (python-telegram-bot)
4. **PostgreSQL** (база данных)
5. **Redis** (кэширование, очереди)
6. **Celery Workers** (асинхронная обработка)
7. **Prometheus** (метрики)
8. **Grafana** (визуализация)
9. **Loki** (логи)

---

## 📦 Варианты развертывания

### ⭐ Вариант 1: Локальное развертывание (Development) - **ОСНОВНОЙ**

**Для разработки и тестирования:**

**Важно:** Это основной вариант развертывания для данного проекта. Система будет работать локально на машине разработчика/пользователя.

**Требования:**
- Python 3.11+
- Node.js 18+
- PostgreSQL 14+ (или SQLite для простоты в development)
- Redis 7+ (опционально, можно использовать in-memory для development)

**Процесс:**
1. Клонирование репозитория
2. Установка зависимостей (Python и Node.js)
3. Настройка переменных окружения (.env)
4. Инициализация БД (Alembic миграции или SQLite для простоты)
5. Запуск сервисов локально

**Структура:**
```
project/
├── backend/          # FastAPI приложение
├── frontend/         # React приложение
├── bot/              # Telegram бот
├── storage/          # Локальное хранилище файлов
│   ├── documents/
│   ├── images/
│   ├── heatmaps/
│   └── models/
└── scripts/          # Скрипты для запуска
```

**Упрощенная версия (без PostgreSQL и Redis):**
- Можно использовать SQLite вместо PostgreSQL для локальной разработки
- Можно использовать in-memory Redis или вообще без Redis (с ограничениями)
- Все сервисы запускаются на одной машине

---

### Вариант 2: Серверное развертывание (Production) - **ОПЦИОНАЛЬНО**

**Для production окружения:**

**Примечание:** Этот вариант опционален и может быть использован в будущем, если потребуется серверное развертывание. Основной вариант - локальное развертывание.

**Архитектура:**
```
┌─────────────────────────────────────────────────┐
│              Reverse Proxy (Nginx)              │
│         (SSL Termination, Load Balancing)       │
└───────────────┬─────────────────────────────────┘
                │
    ┌───────────┴───────────┐
    │                       │
┌───▼────────┐      ┌───────▼────────┐
│  Frontend  │      │   Backend API   │
│  (React)   │      │   (FastAPI)     │
│  :3000     │      │   :8000         │
└────────────┘      └────────┬────────┘
                             │
                ┌────────────┼────────────┐
                │            │            │
         ┌──────▼─────┐ ┌───▼──────┐ ┌───▼──────┐
         │ PostgreSQL │ │  Redis  │ │  Celery  │
         │   :5432    │ │  :6379   │ │ Workers │
         └────────────┘ └──────────┘ └──────────┘
                │
         ┌──────▼──────┐
         │ Telegram Bot│
         │  (Python)   │
         └─────────────┘
```

---

## 🚀 Процесс развертывания

### Шаг 1: Подготовка сервера

**Требования к серверу:**
- OS: Ubuntu 22.04 LTS (рекомендуется) или Debian 11+
- CPU: минимум 4 ядра (рекомендуется 8+)
- RAM: минимум 8GB (рекомендуется 16GB+)
- Disk: минимум 100GB SSD
- Network: статический IP, открытые порты (80, 443, 22)

**Установка базового ПО:**
```bash
# Обновление системы
sudo apt update && sudo apt upgrade -y

# Установка Python 3.11+
sudo apt install python3.11 python3.11-venv python3-pip -y

# Установка PostgreSQL
sudo apt install postgresql postgresql-contrib -y

# Установка Redis
sudo apt install redis-server -y

# Установка Nginx
sudo apt install nginx -y

# Установка Node.js 18+ (для frontend)
curl -fsSL https://deb.nodesource.com/setup_18.x | sudo -E bash -
sudo apt install nodejs -y

# Установка системных утилит
sudo apt install git curl wget build-essential -y
```

---

### Шаг 2: Настройка базы данных

**PostgreSQL:**
```bash
# Создание пользователя и базы данных
sudo -u postgres psql

CREATE USER pdf_check_auth WITH PASSWORD 'secure_password';
CREATE DATABASE pdf_check_auth OWNER pdf_check_auth;
GRANT ALL PRIVILEGES ON DATABASE pdf_check_auth TO pdf_check_auth;
\q
```

**Настройка PostgreSQL:**
```bash
# Редактирование конфигурации
sudo nano /etc/postgresql/14/main/postgresql.conf

# Рекомендуемые настройки:
max_connections = 100
shared_buffers = 256MB
effective_cache_size = 1GB
maintenance_work_mem = 64MB
checkpoint_completion_target = 0.9
wal_buffers = 16MB
default_statistics_target = 100
random_page_cost = 1.1
effective_io_concurrency = 200
work_mem = 4MB
min_wal_size = 1GB
max_wal_size = 4GB

# Перезапуск PostgreSQL
sudo systemctl restart postgresql
```

---

### Шаг 3: Настройка Redis

**Конфигурация Redis:**
```bash
# Редактирование конфигурации
sudo nano /etc/redis/redis.conf

# Рекомендуемые настройки:
maxmemory 2gb
maxmemory-policy allkeys-lru
save 900 1
save 300 10
save 60 10000

# Перезапуск Redis
sudo systemctl restart redis-server
```

---

### Шаг 4: Развертывание Backend

**Структура директорий:**
```
/opt/pdf-check-auth/
├── backend/
│   ├── src/
│   ├── alembic/
│   ├── requirements.txt
│   └── .env
├── frontend/
│   ├── src/
│   ├── package.json
│   └── .env
├── bot/
│   ├── src/
│   └── .env
├── storage/
│   ├── documents/
│   ├── images/
│   ├── heatmaps/
│   └── models/
└── logs/
```

**Процесс развертывания:**
```bash
# Создание директорий
sudo mkdir -p /opt/pdf-check-auth/{backend,frontend,bot,storage,logs}
sudo chown -R $USER:$USER /opt/pdf-check-auth

# Клонирование репозитория
cd /opt/pdf-check-auth
git clone https://github.com/your-repo/pdf-check-auth.git .

# Установка зависимостей Backend
cd backend
python3.11 -m venv venv
source venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt

# Настройка переменных окружения
cp .env.example .env
nano .env  # Редактирование настроек

# Инициализация БД
alembic upgrade head

# Создание системного пользователя
sudo useradd -r -s /bin/false pdf-check-auth
sudo chown -R pdf-check-auth:pdf-check-auth /opt/pdf-check-auth
```

**Systemd service для Backend:**
```ini
# /etc/systemd/system/pdf-check-auth-api.service
[Unit]
Description=PDF Check Auth API
After=network.target postgresql.service redis.service

[Service]
Type=simple
User=pdf-check-auth
WorkingDirectory=/opt/pdf-check-auth/backend
Environment="PATH=/opt/pdf-check-auth/backend/venv/bin"
ExecStart=/opt/pdf-check-auth/backend/venv/bin/uvicorn src.api.main:app \
    --host 0.0.0.0 \
    --port 8000 \
    --workers 4 \
    --log-level info
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
```

**Запуск:**
```bash
sudo systemctl daemon-reload
sudo systemctl enable pdf-check-auth-api
sudo systemctl start pdf-check-auth-api
sudo systemctl status pdf-check-auth-api
```

---

### Шаг 5: Развертывание Frontend

**Процесс:**
```bash
cd /opt/pdf-check-auth/frontend

# Установка зависимостей
npm install

# Сборка production версии
npm run build

# Результат в директории build/
```

**Nginx конфигурация для Frontend:**
```nginx
# /etc/nginx/sites-available/pdf-check-auth-frontend
server {
    listen 80;
    server_name your-domain.com;
    
    # Редирект на HTTPS
    return 301 https://$server_name$request_uri;
}

server {
    listen 443 ssl http2;
    server_name your-domain.com;
    
    # SSL сертификаты (Let's Encrypt)
    ssl_certificate /etc/letsencrypt/live/your-domain.com/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/your-domain.com/privkey.pem;
    
    # Frontend
    root /opt/pdf-check-auth/frontend/build;
    index index.html;
    
    location / {
        try_files $uri $uri/ /index.html;
    }
    
    # API проксирование
    location /api {
        proxy_pass http://localhost:8000;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection 'upgrade';
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
        proxy_cache_bypass $http_upgrade;
    }
    
    # WebSocket для real-time обновлений
    location /ws {
        proxy_pass http://localhost:8000;
        proxy_http_version 1.1;
        proxy_set_header Upgrade $http_upgrade;
        proxy_set_header Connection "upgrade";
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    }
    
    # Статические файлы
    location /static {
        alias /opt/pdf-check-auth/frontend/build/static;
        expires 1y;
        add_header Cache-Control "public, immutable";
    }
}
```

**Активация:**
```bash
sudo ln -s /etc/nginx/sites-available/pdf-check-auth-frontend /etc/nginx/sites-enabled/
sudo nginx -t
sudo systemctl reload nginx
```

---

### Шаг 6: Развертывание Telegram бота

**Systemd service для бота:**
```ini
# /etc/systemd/system/pdf-check-auth-bot.service
[Unit]
Description=PDF Check Auth Telegram Bot
After=network.target postgresql.service redis.service

[Service]
Type=simple
User=pdf-check-auth
WorkingDirectory=/opt/pdf-check-auth/bot
Environment="PATH=/opt/pdf-check-auth/bot/venv/bin"
ExecStart=/opt/pdf-check-auth/bot/venv/bin/python -m src.bot.bot_main
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
```

**Запуск:**
```bash
sudo systemctl enable pdf-check-auth-bot
sudo systemctl start pdf-check-auth-bot
```

---

### Шаг 7: Развертывание Celery Workers

**Systemd service для Celery:**
```ini
# /etc/systemd/system/pdf-check-auth-celery.service
[Unit]
Description=PDF Check Auth Celery Worker
After=network.target postgresql.service redis.service

[Service]
Type=simple
User=pdf-check-auth
WorkingDirectory=/opt/pdf-check-auth/backend
Environment="PATH=/opt/pdf-check-auth/backend/venv/bin"
ExecStart=/opt/pdf-check-auth/backend/venv/bin/celery -A src.celery_app worker \
    --loglevel=info \
    --concurrency=4 \
    --max-tasks-per-child=1000
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
```

**Celery Beat (для периодических задач):**
```ini
# /etc/systemd/system/pdf-check-auth-celery-beat.service
[Unit]
Description=PDF Check Auth Celery Beat
After=network.target postgresql.service redis.service

[Service]
Type=simple
User=pdf-check-auth
WorkingDirectory=/opt/pdf-check-auth/backend
Environment="PATH=/opt/pdf-check-auth/backend/venv/bin"
ExecStart=/opt/pdf-check-auth/backend/venv/bin/celery -A src.celery_app beat \
    --loglevel=info
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
```

---

### Шаг 8: Настройка SSL (Let's Encrypt)

**Установка Certbot:**
```bash
sudo apt install certbot python3-certbot-nginx -y
```

**Получение сертификата:**
```bash
sudo certbot --nginx -d your-domain.com
```

**Автоматическое обновление:**
```bash
# Certbot автоматически создает cron задачу для обновления
sudo certbot renew --dry-run
```

---

## 🔄 CI/CD Pipeline

### GitHub Actions

**Workflow для автоматического деплоя:**
```yaml
# .github/workflows/deploy.yml
name: Deploy to Production

on:
  push:
    branches:
      - main
  workflow_dispatch:

jobs:
  deploy:
    runs-on: ubuntu-latest
    
    steps:
      - uses: actions/checkout@v3
      
      - name: Setup Python
        uses: actions/setup-python@v4
        with:
          python-version: '3.11'
      
      - name: Setup Node.js
        uses: actions/setup-node@v3
        with:
          node-version: '18'
      
      - name: Run Tests
        run: |
          cd backend
          pip install -r requirements.txt
          pytest
      
      - name: Deploy to Server
        uses: appleboy/ssh-action@master
        with:
          host: ${{ secrets.SERVER_HOST }}
          username: ${{ secrets.SERVER_USER }}
          key: ${{ secrets.SSH_KEY }}
          script: |
            cd /opt/pdf-check-auth
            git pull origin main
            
            # Backend
            cd backend
            source venv/bin/activate
            pip install -r requirements.txt
            alembic upgrade head
            sudo systemctl restart pdf-check-auth-api
            
            # Frontend
            cd ../frontend
            npm install
            npm run build
            sudo systemctl reload nginx
            
            # Bot
            cd ../bot
            source venv/bin/activate
            pip install -r requirements.txt
            sudo systemctl restart pdf-check-auth-bot
            
            # Celery
            sudo systemctl restart pdf-check-auth-celery
```

---

## 📊 Мониторинг в Production

### Prometheus

**Установка:**
```bash
# Скачивание Prometheus
wget https://github.com/prometheus/prometheus/releases/download/v2.45.0/prometheus-2.45.0.linux-amd64.tar.gz
tar xvfz prometheus-*.tar.gz
sudo mv prometheus-2.45.0.linux-amd64 /opt/prometheus
```

**Конфигурация:**
```yaml
# /opt/prometheus/prometheus.yml
global:
  scrape_interval: 15s
  evaluation_interval: 15s

scrape_configs:
  - job_name: 'pdf-check-auth-api'
    static_configs:
      - targets: ['localhost:8000']
  
  - job_name: 'postgresql'
    static_configs:
      - targets: ['localhost:9187']
  
  - job_name: 'redis'
    static_configs:
      - targets: ['localhost:9121']
```

**Systemd service:**
```ini
# /etc/systemd/system/prometheus.service
[Unit]
Description=Prometheus
After=network.target

[Service]
Type=simple
User=prometheus
ExecStart=/opt/prometheus/prometheus \
    --config.file=/opt/prometheus/prometheus.yml \
    --storage.tsdb.path=/opt/prometheus/data
Restart=always

[Install]
WantedBy=multi-user.target
```

---

### Grafana

**Установка:**
```bash
sudo apt install -y software-properties-common
sudo add-apt-repository "deb https://packages.grafana.com/oss/deb stable main"
wget -q -O - https://packages.grafana.com/gpg.key | sudo apt-key add -
sudo apt update
sudo apt install grafana -y
```

**Запуск:**
```bash
sudo systemctl enable grafana-server
sudo systemctl start grafana-server
```

**Доступ:** http://your-domain.com:3000 (по умолчанию admin/admin)

---

### Loki (для логов)

**Установка:**
```bash
# Скачивание Loki
wget https://github.com/grafana/loki/releases/download/v2.9.0/loki-linux-amd64.zip
unzip loki-linux-amd64.zip
sudo mv loki-linux-amd64 /opt/loki
```

**Конфигурация:**
```yaml
# /opt/loki/loki-config.yml
auth_enabled: false

server:
  http_listen_port: 3100

ingester:
  lifecycler:
    address: 127.0.0.1
    ring:
      kvstore:
        store: inmemory
      replication_factor: 1

schema_config:
  configs:
    - from: 2020-10-24
      store: boltdb-shipper
      object_store: filesystem
      schema: v11
      index:
        prefix: index_
        period: 24h

storage_config:
  boltdb_shipper:
    active_index_directory: /opt/loki/index
    cache_location: /opt/loki/boltdb-cache
  filesystem:
    directory: /opt/loki/chunks

limits_config:
  enforce_metric_name: false
  reject_old_samples: true
  reject_old_samples_max_age: 168h
```

---

## 🔒 Безопасность

### Firewall (UFW)

```bash
# Настройка firewall
sudo ufw default deny incoming
sudo ufw default allow outgoing
sudo ufw allow ssh
sudo ufw allow 80/tcp
sudo ufw allow 443/tcp
sudo ufw enable
```

### Fail2Ban

**Установка:**
```bash
sudo apt install fail2ban -y
```

**Конфигурация:**
```ini
# /etc/fail2ban/jail.local
[DEFAULT]
bantime = 3600
findtime = 600
maxretry = 5

[sshd]
enabled = true

[nginx-limit-req]
enabled = true
filter = nginx-limit-req
logpath = /var/log/nginx/error.log
```

---

## 📦 Резервное копирование

### Автоматический бэкап БД

**Скрипт бэкапа:**
```bash
#!/bin/bash
# /opt/pdf-check-auth/scripts/backup_db.sh

BACKUP_DIR="/opt/pdf-check-auth/backups"
DATE=$(date +%Y%m%d_%H%M%S)
DB_NAME="pdf_check_auth"
DB_USER="pdf_check_auth"

# Создание директории для бэкапов
mkdir -p $BACKUP_DIR

# Бэкап БД
pg_dump -U $DB_USER -h localhost $DB_NAME | gzip > $BACKUP_DIR/db_$DATE.sql.gz

# Бэкап файлов
tar -czf $BACKUP_DIR/files_$DATE.tar.gz /opt/pdf-check-auth/storage

# Удаление старых бэкапов (старше 30 дней)
find $BACKUP_DIR -type f -mtime +30 -delete

echo "Backup completed: $DATE"
```

**Cron задача:**
```bash
# Добавление в crontab
crontab -e

# Ежедневный бэкап в 2:00 ночи
0 2 * * * /opt/pdf-check-auth/scripts/backup_db.sh >> /var/log/backup.log 2>&1
```

---

## 🔄 Обновление системы

### Процесс обновления:

**1. Подготовка:**
```bash
# Создание бэкапа перед обновлением
/opt/pdf-check-auth/scripts/backup_db.sh

# Переход в maintenance mode (опционально)
# Можно показать страницу "Обслуживание" пользователям
```

**2. Обновление кода:**
```bash
cd /opt/pdf-check-auth
git pull origin main
```

**3. Обновление зависимостей:**
```bash
# Backend
cd backend
source venv/bin/activate
pip install -r requirements.txt --upgrade

# Frontend
cd ../frontend
npm install
npm run build
```

**4. Миграции БД:**
```bash
cd backend
source venv/bin/activate
alembic upgrade head
```

**5. Перезапуск сервисов:**
```bash
sudo systemctl restart pdf-check-auth-api
sudo systemctl restart pdf-check-auth-bot
sudo systemctl restart pdf-check-auth-celery
sudo systemctl reload nginx
```

**6. Проверка:**
```bash
# Проверка статуса сервисов
sudo systemctl status pdf-check-auth-api
sudo systemctl status pdf-check-auth-bot

# Проверка логов
sudo journalctl -u pdf-check-auth-api -f
```

---

## 📋 Чеклист развертывания

### Перед развертыванием:

- [ ] Сервер подготовлен (OS, зависимости установлены)
- [ ] PostgreSQL настроен и запущен
- [ ] Redis настроен и запущен
- [ ] Nginx установлен и настроен
- [ ] SSL сертификаты получены (Let's Encrypt)
- [ ] Переменные окружения настроены (.env файлы)
- [ ] БД инициализирована (миграции применены)
- [ ] Firewall настроен (UFW)
- [ ] Fail2Ban настроен
- [ ] Системные пользователи созданы
- [ ] Права доступа настроены

### После развертывания:

- [ ] Все сервисы запущены и работают
- [ ] Frontend доступен по HTTPS
- [ ] API доступен и отвечает
- [ ] Telegram бот работает
- [ ] Celery workers обрабатывают задачи
- [ ] Мониторинг настроен (Prometheus, Grafana)
- [ ] Логирование работает
- [ ] Бэкапы настроены
- [ ] Тесты пройдены

---

## ✅ Резюме решений

### Инфраструктура:
- ✅ **⭐ Локальное развертывание** - **ОСНОВНОЙ ВАРИАНТ** (для development и использования)
- ✅ **Серверное развертывание** - опционально (для будущего production, если потребуется)
- ✅ **Nginx** как reverse proxy и для статики (только для серверного варианта)
- ✅ **Systemd** для управления сервисами (только для серверного варианта)

### Локальное развертывание (основной вариант):
- ✅ Все компоненты на одной машине
- ✅ SQLite или PostgreSQL локально
- ✅ Redis локально (или in-memory)
- ✅ Простой запуск через скрипты
- ✅ Не требует настройки сервера

### Безопасность:
- ✅ **SSL/TLS** через Let's Encrypt
- ✅ **Firewall** (UFW)
- ✅ **Fail2Ban** для защиты от брутфорса
- ✅ **Отдельный пользователь** для приложения

### Мониторинг:
- ✅ **Prometheus** для метрик
- ✅ **Grafana** для визуализации
- ✅ **Loki** для логов

### Резервное копирование:
- ✅ **Автоматические бэкапы** БД и файлов
- ✅ **Хранение бэкапов** (30 дней)
- ✅ **Cron задачи** для автоматизации

### CI/CD:
- ✅ **GitHub Actions** для автоматического деплоя
- ✅ **Автоматические тесты** перед деплоем
- ✅ **Zero-downtime** обновления (опционально)

---

**Следующий шаг:** Тестирование (пункт 5).
