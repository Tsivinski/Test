# STAGE_0_SETUP.md - Этап 0: Подготовка и настройка проекта

**Дата создания:** 2025-12-14  
**Статус:** Детальный план реализации  
**Приоритет:** Критично

---

## Цель этапа

Создать фундамент проекта: настроить структуру, окружения, зависимости и базовую инфраструктуру для разработки.

---

## Обзор задач

- **Задача 0.1:** Инициализация проекта
- **Задача 0.2:** Настройка Backend окружения
- **Задача 0.3:** Настройка Frontend окружения
- **Задача 0.4:** Настройка переменных окружения
- **Задача 0.5:** Настройка PostgreSQL/SQLite
- **Задача 0.6:** Настройка Redis (опционально)

**Общее время:** ~8-10 часов

---

## Задача 0.1: Инициализация проекта

### Цель
Создать базовую структуру проекта и настроить систему контроля версий.

### Детальные шаги

#### 1. Создание структуры папок

```bash
# Создать основную структуру
mkdir -p PDF/{backend,frontend,storage,configs,docs}

# Backend структура
mkdir -p PDF/backend/{src,tests,alembic}
mkdir -p PDF/backend/src/{api,models,services,ml,utils,db,bot}
mkdir -p PDF/backend/src/api/{v1,dependencies,middleware}
mkdir -p PDF/backend/src/api/v1/{auth,documents,users,companies,settings,analytics}
mkdir -p PDF/backend/src/models
mkdir -p PDF/backend/src/services
mkdir -p PDF/backend/src/ml/{vision,extraction,authenticity,ensemble}
mkdir -p PDF/backend/src/utils
mkdir -p PDF/backend/src/db
mkdir -p PDF/backend/src/bot/{handlers,ui,services,utils}

# Frontend структура
mkdir -p PDF/frontend/{src,public}
mkdir -p PDF/frontend/src/{components,pages,services,store,hooks,utils,types}
mkdir -p PDF/frontend/src/components/{common,layout,forms,charts}
mkdir -p PDF/frontend/src/pages/{auth,dashboard,documents,settings,analytics}
mkdir -p PDF/frontend/src/services/{api,auth,websocket}
mkdir -p PDF/frontend/src/store/{auth,documents,settings,ui}

# Storage структура
mkdir -p PDF/storage/{documents,models,temp,cache,exports,quarantine}

# Configs
mkdir -p PDF/configs

# Docs
mkdir -p PDF/docs/{architecture,implementation,api,user}
```

**Проверка:**
```bash
tree -L 3 PDF/  # Проверить структуру
```

#### 2. Инициализация Git репозитория

```bash
cd PDF
git init
git branch -M main
```

**Проверка:**
```bash
git status
```

#### 3. Создание .gitignore

Создать файл `PDF/.gitignore`:

```gitignore
# Python
__pycache__/
*.py[cod]
*$py.class
*.so
.Python
build/
develop-eggs/
dist/
downloads/
eggs/
.eggs/
lib/
lib64/
parts/
sdist/
var/
wheels/
*.egg-info/
.installed.cfg
*.egg
MANIFEST
venv/
env/
ENV/
.venv

# IDEs
.vscode/
.idea/
*.swp
*.swo
*~
.DS_Store

# Environment
.env
.env.local
.env.*.local

# Database
*.db
*.sqlite
*.sqlite3

# Logs
*.log
logs/
*.log.*

# Storage
storage/documents/**/*
!storage/documents/.gitkeep
storage/models/**/*
!storage/models/.gitkeep
storage/temp/**/*
storage/cache/**/*
storage/exports/**/*
storage/quarantine/**/*

# ML Models
*.pt
*.pth
*.onnx
*.h5
*.pkl
*.joblib

# Node
node_modules/
npm-debug.log*
yarn-debug.log*
yarn-error.log*
.pnpm-debug.log*
.npm
.eslintcache
.parcel-cache

# Build
dist/
build/
.next/
out/
.nuxt/
.cache/

# Testing
.coverage
.pytest_cache/
htmlcov/
.tox/
.hypothesis/
*.cover
coverage.xml
*.coverage

# Jupyter
.ipynb_checkpoints
*.ipynb

# Alembic
alembic/versions/*.pyc

# Temporary files
*.tmp
*.temp
*.bak
*.swp
*~

# OS
Thumbs.db
.DS_Store

# Project specific
*.pdf
!docs/**/*.pdf
```

**Проверка:**
```bash
git check-ignore -v .env node_modules/
```

#### 4. Создание базового README.md

Создать файл `PDF/README.md`:

```markdown
# PDF Check Auth Bot

Система для проверки подлинности банковских чеков с использованием AI/ML.

## Структура проекта

- `backend/` - Backend на FastAPI
- `frontend/` - Frontend на React
- `storage/` - Хранилище файлов и моделей
- `docs/` - Документация
- `configs/` - Конфигурационные файлы

## Быстрый старт

См. документацию в `docs/implementation/`

## Лицензия

[Указать лицензию]
```

**Проверка:**
```bash
cat README.md
```

### Критерии готовности

- [ ] Структура папок создана
- [ ] Git репозиторий инициализирован
- [ ] .gitignore создан и протестирован
- [ ] README.md создан
- [ ] Все файлы закоммичены в Git

### Возможные проблемы

1. **Проблема:** Неправильные права доступа к папкам
   - **Решение:** `chmod -R 755 PDF/`

2. **Проблема:** Git не инициализирован
   - **Решение:** Проверить установку Git: `git --version`

### Следующие шаги

Переход к задаче 0.2 (Настройка Backend окружения)

---

## Задача 0.2: Настройка Backend окружения

### Цель
Настроить Python окружение для Backend с установкой всех необходимых зависимостей.

### Детальные шаги

#### 1. Создание виртуального окружения

```bash
cd PDF/backend
python3.11 -m venv venv
# Или если python3.11 не установлен:
python3 -m venv venv
```

**Активация:**
```bash
# Linux/Mac
source venv/bin/activate

# Windows
venv\Scripts\activate
```

**Проверка:**
```bash
which python  # Должен показать путь к venv
python --version  # Должен быть Python 3.11+
```

#### 2. Создание requirements.txt

Создать файл `PDF/backend/requirements.txt`:

```txt
# Web Framework
fastapi==0.104.1
uvicorn[standard]==0.24.0
python-multipart==0.0.6

# Database
sqlalchemy==2.0.23
alembic==1.12.1
asyncpg==0.29.0
psycopg2-binary==2.9.9

# Authentication & Security
python-jose[cryptography]==3.3.0
passlib[bcrypt]==1.7.4
python-multipart==0.0.6
argon2-cffi==23.1.0

# Redis & Caching
redis==5.0.1
hiredis==2.2.3

# Task Queue
celery==5.3.4
flower==2.0.1

# ML & AI
torch==2.1.0
torchvision==0.16.0
transformers==4.35.0
onnxruntime==1.16.0
opencv-python==4.8.1.78
pillow==10.1.0
numpy==1.24.3
scikit-learn==1.3.2

# OCR
pytesseract==0.3.10
easyocr==1.7.0
paddlepaddle==2.5.2
paddleocr==2.7.0.3

# PDF Processing
PyMuPDF==1.23.5
pikepdf==8.10.1

# Validation
pydantic==2.5.0
pydantic-settings==2.1.0
email-validator==2.1.0

# Utilities
python-dotenv==1.0.0
structlog==23.2.0
python-dateutil==2.8.2
pytz==2023.3

# Telegram Bot
python-telegram-bot==20.7

# Monitoring (опционально)
prometheus-client==0.19.0

# Testing
pytest==7.4.3
pytest-asyncio==0.21.1
pytest-cov==4.1.0
httpx==0.25.2
faker==20.1.0

# Development
black==23.11.0
ruff==0.1.6
mypy==1.7.1
pre-commit==3.5.0
```

**Проверка:**
```bash
cat requirements.txt
```

#### 3. Установка зависимостей

```bash
pip install --upgrade pip
pip install -r requirements.txt
```

**Проверка:**
```bash
pip list | grep fastapi
pip list | grep sqlalchemy
python -c "import fastapi; print(fastapi.__version__)"
```

#### 4. Создание базовых __init__.py файлов

```bash
# Создать все __init__.py
touch backend/src/__init__.py
touch backend/src/api/__init__.py
touch backend/src/api/v1/__init__.py
touch backend/src/models/__init__.py
touch backend/src/services/__init__.py
touch backend/src/ml/__init__.py
touch backend/src/utils/__init__.py
touch backend/src/db/__init__.py
touch backend/src/bot/__init__.py
```

**Содержимое `backend/src/__init__.py`:**
```python
"""PDF Check Auth Bot - Backend Package"""
__version__ = "0.1.0"
```

#### 5. Создание базового main.py

Создать файл `PDF/backend/src/main.py`:

```python
"""Main FastAPI application"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

app = FastAPI(
    title="PDF Check Auth API",
    description="API for PDF check authenticity verification",
    version="0.1.0"
)

# CORS middleware (настроить позже)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],  # В production указать конкретные домены
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/")
async def root():
    return {"message": "PDF Check Auth API", "version": "0.1.0"}

@app.get("/health")
async def health():
    return {"status": "healthy"}
```

**Проверка:**
```bash
cd backend
python -m src.main
# Или
uvicorn src.main:app --reload
```

#### 6. Создание базового config.py

Создать файл `PDF/backend/src/config.py`:

```python
"""Configuration management"""
from pydantic_settings import BaseSettings
from typing import Optional

class Settings(BaseSettings):
    """Application settings"""
    
    # App
    APP_NAME: str = "PDF Check Auth"
    APP_VERSION: str = "0.1.0"
    DEBUG: bool = False
    
    # Database
    DATABASE_URL: str = "postgresql://user:password@localhost/dbname"
    # Для SQLite в development:
    # DATABASE_URL: str = "sqlite:///./app.db"
    
    # Redis
    REDIS_URL: str = "redis://localhost:6379/0"
    REDIS_ENABLED: bool = True
    
    # Security
    SECRET_KEY: str = "change-this-secret-key-in-production"
    JWT_SECRET: str = "change-this-jwt-secret-in-production"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    
    # File Storage
    STORAGE_PATH: str = "./storage"
    MAX_FILE_SIZE: int = 50 * 1024 * 1024  # 50MB
    ALLOWED_EXTENSIONS: list = [".pdf"]
    
    # ML
    ML_MODELS_PATH: str = "./storage/models"
    
    # Telegram
    TELEGRAM_BOT_TOKEN: Optional[str] = None
    
    class Config:
        env_file = ".env"
        case_sensitive = True

settings = Settings()
```

**Проверка:**
```bash
python -c "from src.config import settings; print(settings.APP_NAME)"
```

### Критерии готовности

- [ ] Виртуальное окружение создано и активировано
- [ ] requirements.txt создан
- [ ] Все зависимости установлены без ошибок
- [ ] Базовый main.py создан и запускается
- [ ] config.py создан и загружает настройки
- [ ] Все __init__.py файлы созданы

### Возможные проблемы

1. **Проблема:** Python 3.11 не установлен
   - **Решение:** Установить Python 3.11+ или использовать доступную версию

2. **Проблема:** Ошибки при установке зависимостей
   - **Решение:** 
     - Обновить pip: `pip install --upgrade pip`
     - Установить системные зависимости (для некоторых пакетов)
     - Использовать более старые версии проблемных пакетов

3. **Проблема:** Не импортируется модуль
   - **Решение:** Проверить PYTHONPATH и структуру импортов

### Тестирование

```bash
# Проверить импорты
python -c "import fastapi, sqlalchemy, pydantic; print('OK')"

# Запустить тестовый сервер
uvicorn src.main:app --reload --port 8000

# Проверить endpoints
curl http://localhost:8000/
curl http://localhost:8000/health
```

### Следующие шаги

Переход к задаче 0.3 (Настройка Frontend окружения) или 0.4 (Настройка переменных окружения)

---

## Задача 0.3: Настройка Frontend окружения

### Цель
Настроить React окружение для Frontend с TypeScript и всеми необходимыми зависимостями.

### Детальные шаги

#### 1. Инициализация React проекта

```bash
cd PDF/frontend

# Вариант 1: Vite (рекомендуется)
npm create vite@latest . -- --template react-ts

# Вариант 2: Create React App
npx create-react-app . --template typescript
```

**Проверка:**
```bash
ls -la
cat package.json
```

#### 2. Обновление package.json

Обновить `PDF/frontend/package.json`:

```json
{
  "name": "pdf-check-auth-frontend",
  "version": "0.1.0",
  "private": true,
  "type": "module",
  "scripts": {
    "dev": "vite",
    "build": "tsc && vite build",
    "preview": "vite preview",
    "lint": "eslint . --ext ts,tsx --report-unused-disable-directives --max-warnings 0",
    "format": "prettier --write \"src/**/*.{ts,tsx,json,css}\""
  },
  "dependencies": {
    "react": "^18.2.0",
    "react-dom": "^18.2.0",
    "react-router-dom": "^6.20.0",
    "axios": "^1.6.2",
    "zustand": "^4.4.7",
    "@tanstack/react-query": "^5.12.2",
    "react-hook-form": "^7.48.2",
    "zod": "^3.22.4",
    "@hookform/resolvers": "^3.3.2",
    "react-hot-toast": "^2.4.1",
    "date-fns": "^2.30.0",
    "chart.js": "^4.4.0",
    "react-chartjs-2": "^5.2.0",
    "react-zoom-pan-pinch": "^3.0.0",
    "react-dropzone": "^14.2.3",
    "react-image-viewer": "^1.0.0"
  },
  "devDependencies": {
    "@types/react": "^18.2.43",
    "@types/react-dom": "^18.2.17",
    "@typescript-eslint/eslint-plugin": "^6.14.0",
    "@typescript-eslint/parser": "^6.14.0",
    "@vitejs/plugin-react": "^4.2.1",
    "typescript": "^5.2.2",
    "vite": "^5.0.8",
    "eslint": "^8.55.0",
    "eslint-plugin-react-hooks": "^4.6.0",
    "eslint-plugin-react-refresh": "^0.4.5",
    "prettier": "^3.1.0",
    "tailwindcss": "^3.3.6",
    "autoprefixer": "^10.4.16",
    "postcss": "^8.4.32"
  }
}
```

#### 3. Установка зависимостей

```bash
npm install
```

**Проверка:**
```bash
npm list --depth=0
```

#### 4. Настройка TypeScript

Создать/обновить `PDF/frontend/tsconfig.json`:

```json
{
  "compilerOptions": {
    "target": "ES2020",
    "useDefineForClassFields": true,
    "lib": ["ES2020", "DOM", "DOM.Iterable"],
    "module": "ESNext",
    "skipLibCheck": true,
    "moduleResolution": "bundler",
    "allowImportingTsExtensions": true,
    "resolveJsonModule": true,
    "isolatedModules": true,
    "noEmit": true,
    "jsx": "react-jsx",
    "strict": true,
    "noUnusedLocals": true,
    "noUnusedParameters": true,
    "noFallthroughCasesInSwitch": true,
    "baseUrl": ".",
    "paths": {
      "@/*": ["src/*"],
      "@/components/*": ["src/components/*"],
      "@/pages/*": ["src/pages/*"],
      "@/services/*": ["src/services/*"],
      "@/store/*": ["src/store/*"],
      "@/utils/*": ["src/utils/*"],
      "@/types/*": ["src/types/*"]
    }
  },
  "include": ["src"],
  "references": [{ "path": "./tsconfig.node.json" }]
}
```

#### 5. Настройка Vite

Обновить `PDF/frontend/vite.config.ts`:

```typescript
import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import path from 'path'

export default defineConfig({
  plugins: [react()],
  resolve: {
    alias: {
      '@': path.resolve(__dirname, './src'),
    },
  },
  server: {
    port: 3000,
    proxy: {
      '/api': {
        target: 'http://localhost:8000',
        changeOrigin: true,
      },
    },
  },
})
```

#### 6. Настройка ESLint и Prettier

Создать `PDF/frontend/.eslintrc.cjs`:

```javascript
module.exports = {
  root: true,
  env: { browser: true, es2020: true },
  extends: [
    'eslint:recommended',
    'plugin:@typescript-eslint/recommended',
    'plugin:react-hooks/recommended',
  ],
  ignorePatterns: ['dist', '.eslintrc.cjs'],
  parser: '@typescript-eslint/parser',
  plugins: ['react-refresh'],
  rules: {
    'react-refresh/only-export-components': [
      'warn',
      { allowConstantExport: true },
    ],
  },
}
```

Создать `PDF/frontend/.prettierrc`:

```json
{
  "semi": false,
  "singleQuote": true,
  "tabWidth": 2,
  "trailingComma": "es5",
  "printWidth": 100
}
```

#### 7. Создание базовой структуры

Создать базовые файлы:

`PDF/frontend/src/main.tsx`:
```typescript
import React from 'react'
import ReactDOM from 'react-dom/client'
import App from './App'
import './index.css'

ReactDOM.createRoot(document.getElementById('root')!).render(
  <React.StrictMode>
    <App />
  </React.StrictMode>
)
```

`PDF/frontend/src/App.tsx`:
```typescript
import { BrowserRouter } from 'react-router-dom'
import AppRouter from './components/AppRouter'

function App() {
  return (
    <BrowserRouter>
      <AppRouter />
    </BrowserRouter>
  )
}

export default App
```

`PDF/frontend/src/components/AppRouter.tsx`:
```typescript
import { Routes, Route } from 'react-router-dom'

function AppRouter() {
  return (
    <Routes>
      <Route path="/" element={<div>PDF Check Auth</div>} />
      <Route path="/health" element={<div>Health Check</div>} />
    </Routes>
  )
}

export default AppRouter
```

#### 8. Настройка Tailwind CSS (опционально)

```bash
npm install -D tailwindcss postcss autoprefixer
npx tailwindcss init -p
```

Обновить `tailwind.config.js`:
```javascript
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {},
  },
  plugins: [],
}
```

### Критерии готовности

- [ ] React проект инициализирован
- [ ] Все зависимости установлены
- [ ] TypeScript настроен
- [ ] Vite настроен с алиасами
- [ ] ESLint и Prettier настроены
- [ ] Базовые компоненты созданы
- [ ] Проект запускается: `npm run dev`

### Возможные проблемы

1. **Проблема:** Node.js версия слишком старая
   - **Решение:** Установить Node.js 18+

2. **Проблема:** Ошибки при установке зависимостей
   - **Решение:** Очистить кэш: `npm cache clean --force`

3. **Проблема:** TypeScript ошибки
   - **Решение:** Проверить tsconfig.json и версию TypeScript

### Тестирование

```bash
# Запустить dev сервер
npm run dev

# Проверить в браузере
# http://localhost:3000

# Проверить линтинг
npm run lint

# Проверить форматирование
npm run format
```

### Следующие шаги

Переход к задаче 0.4 (Настройка переменных окружения)

---

## Задача 0.4: Настройка переменных окружения

### Цель
Создать систему управления переменными окружения для Backend и Frontend.

### Детальные шаги

#### 1. Создание .env.example для Backend

Создать файл `PDF/backend/.env.example`:

```env
# Application
APP_NAME=PDF Check Auth
APP_VERSION=0.1.0
DEBUG=True
ENVIRONMENT=development

# Database
DATABASE_URL=postgresql://user:password@localhost:5432/pdf_check_auth
# Для SQLite:
# DATABASE_URL=sqlite:///./app.db

# Redis
REDIS_URL=redis://localhost:6379/0
REDIS_ENABLED=True

# Security
SECRET_KEY=change-this-secret-key-in-production-use-openssl-rand-hex-32
JWT_SECRET=change-this-jwt-secret-in-production-use-openssl-rand-hex-32
JWT_ALGORITHM=HS256
ACCESS_TOKEN_EXPIRE_MINUTES=60
REFRESH_TOKEN_EXPIRE_DAYS=7

# File Storage
STORAGE_PATH=./storage
MAX_FILE_SIZE=52428800
ALLOWED_EXTENSIONS=.pdf

# ML Models
ML_MODELS_PATH=./storage/models

# Telegram Bot
TELEGRAM_BOT_TOKEN=your-telegram-bot-token-here

# CORS
CORS_ORIGINS=http://localhost:3000,http://localhost:5173

# Logging
LOG_LEVEL=INFO
LOG_FORMAT=json

# Celery
CELERY_BROKER_URL=redis://localhost:6379/0
CELERY_RESULT_BACKEND=redis://localhost:6379/0
```

#### 2. Создание .env для Backend (development)

```bash
cd PDF/backend
cp .env.example .env
```

**Важно:** Обновить значения в `.env` для вашего окружения.

#### 3. Генерация секретных ключей

```bash
# Генерация SECRET_KEY
python -c "import secrets; print(secrets.token_hex(32))"

# Генерация JWT_SECRET
python -c "import secrets; print(secrets.token_hex(32))"
```

Вставить сгенерированные ключи в `.env`.

#### 4. Обновление config.py для загрузки .env

Убедиться, что `PDF/backend/src/config.py` правильно загружает переменные:

```python
from pydantic_settings import BaseSettings
from pydantic import Field
import os
from pathlib import Path

# Определить путь к .env файлу
env_path = Path(__file__).parent.parent / ".env"

class Settings(BaseSettings):
    # ... (существующие поля)
    
    class Config:
        env_file = str(env_path) if env_path.exists() else None
        env_file_encoding = 'utf-8'
        case_sensitive = True
```

#### 5. Создание .env.example для Frontend

Создать файл `PDF/frontend/.env.example`:

```env
# API
VITE_API_URL=http://localhost:8000
VITE_API_VERSION=v1

# WebSocket
VITE_WS_URL=ws://localhost:8000

# Features
VITE_ENABLE_ANALYTICS=true
VITE_ENABLE_EXPORT=true
```

#### 6. Создание .env для Frontend

```bash
cd PDF/frontend
cp .env.example .env
```

#### 7. Создание утилиты для загрузки переменных Frontend

Создать файл `PDF/frontend/src/config.ts`:

```typescript
interface Config {
  apiUrl: string
  apiVersion: string
  wsUrl: string
  enableAnalytics: boolean
  enableExport: boolean
}

const config: Config = {
  apiUrl: import.meta.env.VITE_API_URL || 'http://localhost:8000',
  apiVersion: import.meta.env.VITE_API_VERSION || 'v1',
  wsUrl: import.meta.env.VITE_WS_URL || 'ws://localhost:8000',
  enableAnalytics: import.meta.env.VITE_ENABLE_ANALYTICS === 'true',
  enableExport: import.meta.env.VITE_ENABLE_EXPORT === 'true',
}

export default config
```

#### 8. Добавление .env в .gitignore

Убедиться, что `.env` файлы в .gitignore (уже добавлено в задаче 0.1).

### Критерии готовности

- [ ] .env.example создан для Backend
- [ ] .env создан для Backend с реальными значениями
- [ ] Секретные ключи сгенерированы
- [ ] config.py загружает переменные из .env
- [ ] .env.example создан для Frontend
- [ ] .env создан для Frontend
- [ ] config.ts создан для Frontend
- [ ] .env файлы в .gitignore

### Тестирование

```bash
# Backend
cd PDF/backend
python -c "from src.config import settings; print(settings.DATABASE_URL)"

# Frontend
cd PDF/frontend
npm run dev
# Проверить в консоли браузера: console.log(import.meta.env)
```

### Следующие шаги

Переход к задаче 0.5 (Настройка PostgreSQL/SQLite)

---

## Задача 0.5: Настройка PostgreSQL/SQLite

### Цель
Настроить базу данных для разработки (PostgreSQL или SQLite).

### Детальные шаги

#### Вариант A: PostgreSQL (рекомендуется для production)

#### 1. Установка PostgreSQL

```bash
# Ubuntu/Debian
sudo apt update
sudo apt install postgresql postgresql-contrib

# Mac (Homebrew)
brew install postgresql@14

# Windows
# Скачать с https://www.postgresql.org/download/windows/
```

**Проверка:**
```bash
psql --version
```

#### 2. Создание базы данных

```bash
# Войти в PostgreSQL
sudo -u postgres psql

# Создать базу данных
CREATE DATABASE pdf_check_auth;

# Создать пользователя
CREATE USER pdf_user WITH PASSWORD 'your_password_here';

# Выдать права
GRANT ALL PRIVILEGES ON DATABASE pdf_check_auth TO pdf_user;

# Выйти
\q
```

#### 3. Обновление .env

Обновить `DATABASE_URL` в `PDF/backend/.env`:

```env
DATABASE_URL=postgresql://pdf_user:your_password_here@localhost:5432/pdf_check_auth
```

#### 4. Тестирование подключения

Создать тестовый скрипт `PDF/backend/test_db_connection.py`:

```python
"""Test database connection"""
import asyncio
from sqlalchemy import create_engine, text
from src.config import settings

async def test_connection():
    engine = create_engine(settings.DATABASE_URL)
    with engine.connect() as conn:
        result = conn.execute(text("SELECT version()"))
        print(f"PostgreSQL version: {result.fetchone()[0]}")
    print("Database connection successful!")

if __name__ == "__main__":
    asyncio.run(test_connection())
```

**Запуск:**
```bash
python test_db_connection.py
```

#### Вариант B: SQLite (для простоты в development)

#### 1. Обновление .env

```env
DATABASE_URL=sqlite:///./app.db
```

#### 2. Тестирование подключения

```python
# test_db_connection.py
from sqlalchemy import create_engine, text
from src.config import settings

engine = create_engine(settings.DATABASE_URL)
with engine.connect() as conn:
    result = conn.execute(text("SELECT sqlite_version()"))
    print(f"SQLite version: {result.fetchone()[0]}")
print("Database connection successful!")
```

### Критерии готовности

- [ ] База данных установлена
- [ ] База данных создана
- [ ] Пользователь создан (для PostgreSQL)
- [ ] DATABASE_URL настроен в .env
- [ ] Подключение протестировано

### Возможные проблемы

1. **Проблема:** PostgreSQL не запущен
   - **Решение:** 
     ```bash
     # Linux
     sudo systemctl start postgresql
     
     # Mac
     brew services start postgresql@14
     ```

2. **Проблема:** Ошибка подключения
   - **Решение:** Проверить DATABASE_URL, права пользователя, firewall

### Следующие шаги

Переход к задаче 0.6 (Настройка Redis) или к Этапу 1

---

## Задача 0.6: Настройка Redis (опционально)

### Цель
Настроить Redis для кэширования и очередей задач.

### Детальные шаги

#### 1. Установка Redis

```bash
# Ubuntu/Debian
sudo apt install redis-server

# Mac (Homebrew)
brew install redis

# Windows
# Скачать с https://redis.io/download или использовать WSL
```

**Проверка:**
```bash
redis-cli --version
```

#### 2. Запуск Redis

```bash
# Linux
sudo systemctl start redis-server
sudo systemctl enable redis-server

# Mac
brew services start redis

# Проверка
redis-cli ping  # Должен вернуть PONG
```

#### 3. Обновление .env

Убедиться, что в `PDF/backend/.env`:

```env
REDIS_URL=redis://localhost:6379/0
REDIS_ENABLED=True
```

#### 4. Тестирование подключения

Создать тестовый скрипт `PDF/backend/test_redis_connection.py`:

```python
"""Test Redis connection"""
import redis
from src.config import settings

def test_connection():
    r = redis.from_url(settings.REDIS_URL)
    r.set("test_key", "test_value")
    value = r.get("test_key")
    print(f"Redis test: {value.decode()}")
    r.delete("test_key")
    print("Redis connection successful!")

if __name__ == "__main__":
    test_connection()
```

**Запуск:**
```bash
python test_redis_connection.py
```

#### 5. Альтернатива: In-memory Redis для development

Если Redis не нужен на данном этапе, можно использовать in-memory кэш:

```python
# В config.py
REDIS_ENABLED: bool = False  # Использовать in-memory кэш
```

### Критерии готовности

- [ ] Redis установлен
- [ ] Redis запущен
- [ ] REDIS_URL настроен в .env
- [ ] Подключение протестировано

### Возможные проблемы

1. **Проблема:** Redis не запущен
   - **Решение:** Запустить сервис (см. выше)

2. **Проблема:** Порт 6379 занят
   - **Решение:** Изменить порт в конфигурации Redis

### Следующие шаги

Переход к Этапу 1 (База данных и модели)

---

## Итоговая проверка Этапа 0

### Чеклист готовности

- [ ] Структура проекта создана
- [ ] Git репозиторий инициализирован
- [ ] Backend окружение настроено
- [ ] Frontend окружение настроено
- [ ] Переменные окружения настроены
- [ ] База данных настроена и работает
- [ ] Redis настроен (опционально)
- [ ] Все тесты подключений пройдены

### Тестирование всего этапа

```bash
# Backend
cd PDF/backend
source venv/bin/activate
python -m src.main  # Должен запуститься без ошибок

# Frontend
cd PDF/frontend
npm run dev  # Должен запуститься на http://localhost:3000

# Проверка endpoints
curl http://localhost:8000/
curl http://localhost:8000/health
```

### Следующий этап

Переход к **Этапу 1: База данных и модели**

---

**Этап 0 завершен!**
