# TELEGRAM_BOT_ARCHITECTURE.md - Архитектура Telegram бота

**Дата:** 2025-12-14  
**Статус:** Концептуальное проектирование

---

## 🎯 Цель документа

Определить архитектуру Telegram бота для системы PDF Check Auth: команды, функционал, интеграция с системой, UX/UI в боте.

---

## 🤖 Общая архитектура

### Роль бота в системе:

Telegram бот является **альтернативным интерфейсом** для работы с системой, наравне с веб-интерфейсом.

**Принципы:**
- Единая база данных с веб-интерфейсом
- Синхронизация данных в реальном времени
- Те же функции, что и в вебе (с учетом ограничений Telegram)
- Удобный мобильный интерфейс

---

## 🛠️ Технологии

### Библиотека:

**python-telegram-bot** (v20+) - современная асинхронная библиотека

**Преимущества:**
- Асинхронная обработка
- Type hints поддержка
- Хорошая документация
- Активная разработка

### Структура проекта:

```
src/bot/
├── __init__.py
├── bot_main.py              # Главный файл бота
├── config.py                # Конфигурация бота
│
├── handlers/                # Обработчики
│   ├── __init__.py
│   ├── command_handler.py  # Обработка команд (/start, /help, etc.)
│   ├── message_handler.py  # Обработка сообщений
│   ├── document_handler.py # Обработка документов
│   ├── callback_handler.py # Обработка callback кнопок
│   └── error_handler.py    # Обработка ошибок
│
├── ui/                      # UI компоненты
│   ├── keyboards.py        # Клавиатуры (inline и reply)
│   ├── messages.py         # Шаблоны сообщений
│   ├── formatting.py       # Форматирование текста
│   └── navigation.py       # Навигация по меню
│
├── services/                # Сервисы
│   ├── auth_service.py     # Аутентификация
│   ├── document_service.py # Работа с документами
│   └── notification_service.py # Уведомления
│
└── utils/                   # Утилиты
    ├── validators.py        # Валидация данных
    └── helpers.py           # Вспомогательные функции
```

---

## 🔐 Аутентификация и регистрация

### Процесс регистрации:

#### Команда `/start` или `/register`

**Шаги:**
1. Бот проверяет, зарегистрирован ли пользователь
2. Если нет - запускается процесс регистрации
3. Запрос названия компании
4. Создание компании в БД (если не существует)
5. Создание пользователя и привязка к компании
6. Приветственное сообщение с инструкциями

**Реализация:**
```python
from telegram import Update
from telegram.ext import ContextTypes, ConversationHandler

REGISTRATION_STATE = {
    ASK_COMPANY: 1,
    ASK_NAME: 2,
    CONFIRM: 3
}

async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    telegram_id = user.id
    
    # Проверяем, зарегистрирован ли пользователь
    user_db = await db.get_user_by_telegram_id(telegram_id)
    
    if user_db:
        # Пользователь уже зарегистрирован
        await send_main_menu(update, context)
    else:
        # Начинаем регистрацию
        await update.message.reply_text(
            "👋 Добро пожаловать в PDF Check Auth!\n\n"
            "Для начала работы нужно зарегистрироваться.\n"
            "Введите название вашей компании:"
        )
        return REGISTRATION_STATE['ASK_COMPANY']

async def register_company(update: Update, context: ContextTypes.DEFAULT_TYPE):
    company_name = update.message.text
    
    # Создаем или находим компанию
    company = await db.get_or_create_company(company_name)
    
    # Сохраняем в контексте
    context.user_data['company_id'] = company.id
    
    await update.message.reply_text(
        f"✅ Компания '{company_name}' найдена/создана.\n\n"
        "Введите ваше имя:"
    )
    return REGISTRATION_STATE['ASK_NAME']

async def register_name(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    name = update.message.text
    company_id = context.user_data['company_id']
    
    # Создаем пользователя
    user_db = await db.create_user(
        telegram_id=user.id,
        first_name=name,
        username=user.username,
        company_id=company_id,
        role='user'  # Стандартная роль
    )
    
    await update.message.reply_text(
        f"✅ Регистрация завершена!\n\n"
        f"Добро пожаловать, {name}!\n\n"
        "Теперь вы можете загружать документы для анализа."
    )
    
    await send_main_menu(update, context)
    return ConversationHandler.END
```

---

### Связывание с веб-аккаунтом:

#### Команда `/link` - связывание с веб-аккаунтом

**Процесс:**
1. Пользователь в вебе генерирует код связывания
2. Пользователь отправляет боту команду `/link <код>`
3. Бот проверяет код и связывает Telegram ID с веб-аккаунтом

**Реализация:**
```python
async def link_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    telegram_id = user.id
    
    if len(context.args) == 0:
        await update.message.reply_text(
            "🔗 Связывание с веб-аккаунтом\n\n"
            "Для связывания:\n"
            "1. Зайдите в веб-интерфейс\n"
            "2. Перейдите в Настройки → Telegram\n"
            "3. Скопируйте код связывания\n"
            "4. Отправьте боту команду: /link <код>\n\n"
            "Пример: /link ABC123XYZ"
        )
        return
    
    link_code = context.args[0]
    
    # Проверяем код через API
    response = await api.post('/auth/telegram/link', {
        'code': link_code,
        'telegram_id': telegram_id
    })
    
    if response.status_code == 200:
        await update.message.reply_text(
            "✅ Аккаунт успешно связан с веб-интерфейсом!\n\n"
            "Теперь ваши документы и настройки синхронизированы."
        )
    else:
        await update.message.reply_text(
            "❌ Ошибка связывания.\n"
            "Проверьте правильность кода или попробуйте сгенерировать новый код в веб-интерфейсе."
        )
```

---

## 📄 Загрузка и обработка документов

### Загрузка документа:

**Процесс:**
1. Пользователь отправляет PDF файл боту
2. Бот сохраняет файл
3. Отправляет подтверждение получения
4. Запускает асинхронную обработку
5. Отправляет результаты после обработки

**Реализация:**
```python
async def handle_document(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user = update.effective_user
    document = update.message.document
    
    # Проверка типа файла
    if not document.file_name.endswith('.pdf'):
        await update.message.reply_text(
            "❌ Поддерживаются только PDF файлы.\n"
            "Пожалуйста, отправьте файл в формате PDF."
        )
        return
    
    # Проверка размера (50MB)
    if document.file_size > 50 * 1024 * 1024:
        await update.message.reply_text(
            "❌ Файл слишком большой.\n"
            "Максимальный размер: 50MB"
        )
        return
    
    # Проверка rate limit
    if not await check_rate_limit(user.id, 'document_upload'):
        await update.message.reply_text(
            "⏱ Превышен лимит загрузок.\n"
            "Попробуйте позже."
        )
        return
    
    # Сохраняем файл
    file = await context.bot.get_file(document.file_id)
    file_path = await save_file(file, user.id)
    
    # Создаем задачу обработки
    task = await create_processing_task(
        user_id=user.id,
        file_path=file_path,
        filename=document.file_name
    )
    
    # Отправляем подтверждение
    await update.message.reply_text(
        f"✅ Файл получен: {document.file_name}\n\n"
        f"📊 Размер: {document.file_size / 1024 / 1024:.2f} MB\n"
        f"🔄 Обработка начата...\n\n"
        f"Вы получите уведомление, когда обработка завершится."
    )
    
    # Запускаем обработку асинхронно
    await process_document_async(task.id)
```

---

### Отображение результатов:

**Формат сообщения:**
```python
async def send_analysis_results(update: Update, document: Document):
    results = document.analysis_results
    
    # Формируем сообщение
    message = f"""
📄 <b>Результаты анализа</b>

📋 <b>Файл:</b> {document.filename}
📅 <b>Дата загрузки:</b> {format_date(document.uploaded_at)}

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

🔍 <b>Оценка подлинности:</b>
{get_authenticity_emoji(results.authenticity_status)} {results.authenticity_status}
📊 <b>Уверенность:</b> {results.authenticity_confidence * 100:.1f}%

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

💰 <b>Извлеченные данные:</b>
• <b>Сумма:</b> {results.extracted_data.amount.value} {results.extracted_data.amount.currency}
• <b>Дата:</b> {results.extracted_data.date.value}
• <b>Время:</b> {results.extracted_data.time.value}
• <b>Банк:</b> {results.extracted_data.bank.value}
• <b>Получатель:</b> {results.extracted_data.recipient.value}
• <b>Отправитель:</b> {results.extracted_data.sender.value}
• <b>Статус платежа:</b> {results.extracted_data.payment_status.value}

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

⚠️ <b>Обнаруженные аномалии:</b>
{format_anomalies(results.visual_anomalies)}

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

💡 <b>Рекомендация:</b>
{get_recommendation(results.authenticity_status, results.authenticity_confidence)}
"""
    
    # Кнопки действий
    keyboard = [
        [
            InlineKeyboardButton("📊 Детали", callback_data=f"doc_details_{document.id}"),
            InlineKeyboardButton("🌐 Открыть в вебе", url=f"{WEB_URL}/documents/{document.id}")
        ],
        [
            InlineKeyboardButton("📥 Скачать PDF", callback_data=f"doc_download_{document.id}"),
            InlineKeyboardButton("📋 Мои документы", callback_data="my_documents")
        ]
    ]
    reply_markup = InlineKeyboardMarkup(keyboard)
    
    await update.message.reply_text(
        message,
        parse_mode='HTML',
        reply_markup=reply_markup
    )
```

---

## 🎨 UI компоненты

### Inline клавиатуры:

**Главное меню:**
```python
def create_main_menu_keyboard():
    keyboard = [
        [
            InlineKeyboardButton("📤 Загрузить документ", callback_data="upload_document")
        ],
        [
            InlineKeyboardButton("📋 Мои документы", callback_data="my_documents"),
            InlineKeyboardButton("📊 Статистика", callback_data="statistics")
        ],
        [
            InlineKeyboardButton("⚙️ Настройки", callback_data="settings"),
            InlineKeyboardButton("❓ Помощь", callback_data="help")
        ]
    ]
    
    # Для VIP пользователей добавляем массовую загрузку
    if user.role == 'vip' or user.role == 'admin':
        keyboard.insert(1, [
            InlineKeyboardButton("📦 Массовая загрузка", callback_data="batch_upload")
        ])
    
    # Для админов добавляем админ панель
    if user.role == 'admin':
        keyboard.append([
            InlineKeyboardButton("🔧 Админ панель", callback_data="admin_panel")
        ])
    
    return InlineKeyboardMarkup(keyboard)
```

**Меню документа:**
```python
def create_document_menu_keyboard(document_id: int):
    keyboard = [
        [
            InlineKeyboardButton("📊 Детали", callback_data=f"doc_details_{document_id}"),
            InlineKeyboardButton("🌐 Открыть в вебе", url=f"{WEB_URL}/documents/{document_id}")
        ],
        [
            InlineKeyboardButton("📥 Скачать PDF", callback_data=f"doc_download_{document_id}"),
            InlineKeyboardButton("📤 Экспорт", callback_data=f"doc_export_{document_id}")
        ],
        [
            InlineKeyboardButton("🏷️ Разметить", callback_data=f"doc_label_{document_id}"),
            InlineKeyboardButton("↩️ Назад", callback_data="my_documents")
        ]
    ]
    return InlineKeyboardMarkup(keyboard)
```

**Меню статистики:**
```python
def create_statistics_menu_keyboard():
    keyboard = [
        [
            InlineKeyboardButton("📈 Общая статистика", callback_data="stats_overview"),
            InlineKeyboardButton("📅 По датам", callback_data="stats_dates")
        ],
        [
            InlineKeyboardButton("🏦 По банкам", callback_data="stats_banks"),
            InlineKeyboardButton("📊 По статусам", callback_data="stats_statuses")
        ],
        [
            InlineKeyboardButton("↩️ Главное меню", callback_data="main_menu")
        ]
    ]
    return InlineKeyboardMarkup(keyboard)
```

---

### Reply клавиатуры:

**Быстрые действия:**
```python
def create_quick_reply_keyboard():
    keyboard = [
        [
            KeyboardButton("📤 Загрузить документ"),
            KeyboardButton("📋 Мои документы")
        ],
        [
            KeyboardButton("📊 Статистика"),
            KeyboardButton("⚙️ Настройки")
        ]
    ]
    return ReplyKeyboardMarkup(keyboard, resize_keyboard=True)
```

---

## 📊 Команды бота

### Основные команды:

#### `/start` - Начало работы
- Приветствие
- Регистрация (если не зарегистрирован)
- Главное меню

#### `/help` - Помощь
- Список команд
- FAQ
- Контакты поддержки

#### `/stats` - Статистика
- Личная статистика пользователя
- Графики и диаграммы (текстовые или изображения)

#### `/documents` - Мои документы
- Список загруженных документов
- Фильтры и поиск
- Пагинация

#### `/settings` - Настройки
- Личные настройки
- Уведомления
- Связывание с веб-аккаунтом

#### `/link <код>` - Связывание с веб-аккаунтом
- Связывание Telegram аккаунта с веб-аккаунтом

---

### Команды для VIP пользователей:

#### `/batch` - Массовая загрузка
- Инструкции по массовой загрузке
- Создание batch задачи

---

### Команды для администраторов:

#### `/admin` - Админ панель
- Управление пользователями
- Статистика системы
- Настройки системы

#### `/admin_users` - Управление пользователями
- Список пользователей
- Изменение ролей
- Блокировка/разблокировка

#### `/admin_stats` - Статистика системы
- Общая статистика
- Метрики системы

---

## 📈 Статистика в боте

### Формат отображения:

**Общая статистика:**
```python
async def send_statistics(update: Update, user_id: int):
    stats = await api.get(f'/users/{user_id}/stats')
    
    message = f"""
📊 <b>Ваша статистика</b>

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

📄 <b>Документы:</b>
• Всего загружено: {stats.total_documents}
• Сегодня: {stats.documents_today}
• На этой неделе: {stats.documents_this_week}
• В этом месяце: {stats.documents_this_month}

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

✅ <b>По статусам:</b>
• Обработано: {stats.by_status.completed}
• В обработке: {stats.by_status.processing}
• Ошибки: {stats.by_status.failed}

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

🔍 <b>По подлинности:</b>
• ✅ Подлинных: {stats.by_authenticity.authentic} ({stats.by_authenticity.authentic / stats.total_documents * 100:.1f}%)
• ⚠️ Подозрительных: {stats.by_authenticity.suspicious} ({stats.by_authenticity.suspicious / stats.total_documents * 100:.1f}%)
• ❌ Поддельных: {stats.by_authenticity.fake} ({stats.by_authenticity.fake / stats.total_documents * 100:.1f}%)

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

⏱ <b>Производительность:</b>
• Среднее время обработки: {stats.average_processing_time_seconds:.1f} сек
"""
    
    # График активности (отправляем как изображение)
    chart_image = await generate_activity_chart(stats.upload_timeline)
    
    await update.message.reply_photo(
        photo=chart_image,
        caption=message,
        parse_mode='HTML',
        reply_markup=create_statistics_menu_keyboard()
    )
```

**Генерация графиков:**
```python
async def generate_activity_chart(timeline_data):
    """Генерирует график активности как изображение"""
    import matplotlib.pyplot as plt
    import io
    
    dates = [item['date'] for item in timeline_data]
    counts = [item['count'] for item in timeline_data]
    
    plt.figure(figsize=(10, 6))
    plt.plot(dates, counts, marker='o')
    plt.title('Активность загрузок')
    plt.xlabel('Дата')
    plt.ylabel('Количество документов')
    plt.xticks(rotation=45)
    plt.tight_layout()
    
    # Сохраняем в буфер
    buf = io.BytesIO()
    plt.savefig(buf, format='png')
    buf.seek(0)
    plt.close()
    
    return buf
```

---

## 🔔 Уведомления

### Типы уведомлений:

**1. Завершение обработки документа:**
```python
async def send_processing_complete_notification(user_id: int, document_id: int):
    document = await db.get_document(document_id)
    
    message = f"""
✅ <b>Обработка завершена!</b>

📄 Файл: {document.filename}
🔍 Статус: {document.authenticity_status}
📊 Уверенность: {document.authenticity_confidence * 100:.1f}%

Нажмите кнопку ниже, чтобы посмотреть результаты.
"""
    
    keyboard = [[
        InlineKeyboardButton("📊 Посмотреть результаты", callback_data=f"doc_details_{document_id}")
    ]]
    
    await context.bot.send_message(
        chat_id=user_id,
        text=message,
        parse_mode='HTML',
        reply_markup=InlineKeyboardMarkup(keyboard)
    )
```

**2. Ошибка обработки:**
```python
async def send_processing_error_notification(user_id: int, document_id: int, error: str):
    message = f"""
❌ <b>Ошибка обработки</b>

📄 Файл: {document.filename}
⚠️ Ошибка: {error}

Попробуйте загрузить файл снова или обратитесь в поддержку.
"""
    
    await context.bot.send_message(
        chat_id=user_id,
        text=message,
        parse_mode='HTML'
    )
```

**3. Batch обработка завершена:**
```python
async def send_batch_complete_notification(user_id: int, batch_id: str, results: dict):
    message = f"""
✅ <b>Массовая обработка завершена!</b>

📦 Batch ID: {batch_id}
✅ Обработано: {results['completed']}
❌ Ошибок: {results['failed']}
📊 Всего: {results['total']}

Нажмите кнопку ниже, чтобы посмотреть результаты.
"""
    
    keyboard = [[
        InlineKeyboardButton("📊 Результаты batch", callback_data=f"batch_results_{batch_id}")
    ]]
    
    await context.bot.send_message(
        chat_id=user_id,
        text=message,
        parse_mode='HTML',
        reply_markup=InlineKeyboardMarkup(keyboard)
    )
```

---

## 🔄 Интеграция с веб-интерфейсом

### Синхронизация данных:

**1. Документы:**
- Документы, загруженные через бот → видны в вебе
- Документы, загруженные через веб → видны в боте
- Единая история документов

**2. Настройки:**
- Настройки ИИ синхронизируются (только просмотр в боте)
- Личные настройки синхронизируются
- Уведомления настраиваются отдельно

**3. Статистика:**
- Единая статистика для веба и бота
- Синхронизация в реальном времени

---

### WebSocket для синхронизации:

**Когда документ обработан через веб:**
```python
# В боте подписываемся на WebSocket события
async def setup_websocket_listener(user_id: int):
    async with websockets.connect(f'{WS_URL}/ws/notifications?user_id={user_id}') as ws:
        async for message in ws:
            data = json.loads(message)
            
            if data['type'] == 'document_processed':
                document_id = data['document_id']
                # Отправляем уведомление пользователю
                await send_processing_complete_notification(user_id, document_id)
            
            elif data['type'] == 'document_uploaded_web':
                # Уведомление о загрузке через веб
                await context.bot.send_message(
                    chat_id=user_id,
                    text=f"📄 Новый документ загружен через веб-интерфейс"
                )
```

---

## 🛡️ Безопасность

### Rate Limiting:

**Ограничения:**
- Загрузка документов: 20/час (user), 100/час (vip), 500/час (admin)
- Команды: 200/час
- Callback кнопки: 100/минуту

**Реализация:**
```python
from collections import defaultdict
from datetime import datetime, timedelta

rate_limits = defaultdict(list)

async def check_rate_limit(user_id: int, action: str) -> bool:
    now = datetime.utcnow()
    key = f"{user_id}:{action}"
    
    # Очищаем старые записи
    rate_limits[key] = [
        timestamp for timestamp in rate_limits[key]
        if now - timestamp < timedelta(hours=1)
    ]
    
    # Проверяем лимит
    limits = {
        'document_upload': {'user': 20, 'vip': 100, 'admin': 500},
        'commands': {'user': 200, 'vip': 1000, 'admin': 5000}
    }
    
    user_role = await get_user_role(user_id)
    limit = limits.get(action, {}).get(user_role, 20)
    
    if len(rate_limits[key]) >= limit:
        return False
    
    rate_limits[key].append(now)
    return True
```

---

### Валидация файлов:

```python
async def validate_document(document) -> tuple[bool, str]:
    # Проверка типа
    if not document.file_name.endswith('.pdf'):
        return False, "Поддерживаются только PDF файлы"
    
    # Проверка размера
    if document.file_size > 50 * 1024 * 1024:
        return False, "Файл слишком большой (максимум 50MB)"
    
    # Проверка на вирусы (опционально)
    # ...
    
    return True, "OK"
```

---

## 📱 UX/UI принципы

### Форматирование сообщений:

**Использование HTML разметки:**
- `<b>жирный</b>` - для заголовков
- `<i>курсив</i>` - для выделения
- `<code>код</code>` - для технических данных
- Эмодзи для визуального разделения

**Пример:**
```python
message = """
📄 <b>Результаты анализа</b>

💰 <b>Сумма:</b> 1 234,56 ₽
📅 <b>Дата:</b> 15.01.2025
⏰ <b>Время:</b> 14:30

━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━

🔍 <b>Оценка:</b> ✅ Подлинный
📊 <b>Уверенность:</b> 95.2%
"""
```

---

### Навигация:

**Breadcrumbs:**
- Показываем текущее местоположение
- Кнопка "Назад" для возврата

**Пример:**
```python
def create_breadcrumb(current_page: str):
    breadcrumbs = {
        'main_menu': 'Главное меню',
        'my_documents': 'Мои документы → Главное меню',
        'document_details': 'Детали документа → Мои документы → Главное меню'
    }
    return breadcrumbs.get(current_page, '')
```

---

## 🎯 Резюме решений

### Архитектура:
- ✅ **python-telegram-bot** v20+ (асинхронная)
- ✅ Модульная структура (handlers, ui, services)
- ✅ Интеграция с единой БД

### Функционал:
- ✅ Регистрация и аутентификация
- ✅ Загрузка и обработка документов
- ✅ Отображение результатов анализа
- ✅ Статистика (текстовая + графики)
- ✅ Настройки и уведомления
- ✅ Связывание с веб-аккаунтом

### Интеграция:
- ✅ Единая БД с веб-интерфейсом
- ✅ Синхронизация данных в реальном времени
- ✅ WebSocket для уведомлений
- ✅ Единая статистика

### Безопасность:
- ✅ Rate limiting по ролям
- ✅ Валидация файлов
- ✅ Проверка прав доступа

### UX/UI:
- ✅ Inline и Reply клавиатуры
- ✅ HTML форматирование сообщений
- ✅ Эмодзи для визуального разделения
- ✅ Навигация с breadcrumbs

---

## 🔗 Детальный процесс связывания аккаунтов

### Как работает `/link <код>`

**Полный процесс связывания Telegram аккаунта с веб-аккаунтом:**

---

#### Шаг 1: Генерация кода в веб-интерфейсе

**Страница:** `/settings/telegram-link`

**Что происходит:**
1. Пользователь заходит в веб-интерфейс (уже авторизован)
2. Переходит в Настройки → Telegram
3. Нажимает кнопку "Сгенерировать код связывания"
4. Backend генерирует уникальный код (8 символов: буквы и цифры)
5. Код сохраняется в Redis с TTL 10 минут
6. Генерируется QR код с ссылкой `https://t.me/pdf_check_auth_bot?start=link_ABC123XY`
7. Пользователю показывается код и QR код

**Веб-интерфейс (React компонент):**
```typescript
// pages/SettingsTelegramLink.tsx
import { useState } from 'react';
import { useQuery, useMutation } from '@tanstack/react-query';
import { api } from '../services/api';
import toast from 'react-hot-toast';

const SettingsTelegramLink = () => {
  const [linkCode, setLinkCode] = useState<string | null>(null);
  const [qrCode, setQrCode] = useState<string | null>(null);
  const [expiresAt, setExpiresAt] = useState<Date | null>(null);

  const generateCode = useMutation({
    mutationFn: async () => {
      const response = await api.post('/auth/telegram/generate-link-code');
      return response.data;
    },
    onSuccess: (data) => {
      setLinkCode(data.code);
      setQrCode(data.qr_code);
      setExpiresAt(new Date(data.expires_at));
      toast.success('Код связывания сгенерирован');
    },
    onError: () => {
      toast.error('Ошибка генерации кода');
    }
  });

  return (
    <div className="telegram-link-settings">
      <h4>Связывание с Telegram ботом</h4>
      
      {!linkCode ? (
        <div>
          <p>
            Свяжите ваш Telegram аккаунт с веб-интерфейсом для синхронизации данных.
          </p>
          <button 
            className="btn btn-primary"
            onClick={() => generateCode.mutate()}
            disabled={generateCode.isPending}
          >
            {generateCode.isPending ? 'Генерация...' : 'Сгенерировать код'}
          </button>
        </div>
      ) : (
        <div className="link-code-display">
          <div className="alert alert-info">
            <h5>Код действителен 10 минут</h5>
            <p>Отправьте этот код боту командой: <code>/link {linkCode}</code></p>
          </div>
          
          {/* QR код */}
          {qrCode && (
            <div className="qr-code text-center">
              <img src={qrCode} alt="QR Code" style={{ maxWidth: '300px' }} />
              <p className="mt-2">Или отсканируйте QR код ботом</p>
            </div>
          )}
          
          {/* Код для копирования */}
          <div className="code-display">
            <label>Код связывания:</label>
            <div className="input-group">
              <input 
                type="text" 
                value={linkCode} 
                readOnly 
                className="form-control font-monospace"
              />
              <button 
                className="btn btn-secondary"
                onClick={() => {
                  navigator.clipboard.writeText(linkCode);
                  toast.success('Код скопирован');
                }}
              >
                Копировать
              </button>
            </div>
          </div>
          
          {/* Инструкции */}
          <div className="instructions mt-4">
            <h5>Инструкция:</h5>
            <ol>
              <li>Откройте Telegram</li>
              <li>Найдите бота: <code>@pdf_check_auth_bot</code></li>
              <li>Отправьте команду: <code>/link {linkCode}</code></li>
              <li>Или отсканируйте QR код выше</li>
            </ol>
          </div>
          
          {/* Таймер обратного отсчета */}
          {expiresAt && (
            <div className="countdown mt-3">
              <CountdownTimer targetDate={expiresAt} />
            </div>
          )}
          
          <button 
            className="btn btn-link mt-3"
            onClick={() => {
              setLinkCode(null);
              setQrCode(null);
              setExpiresAt(null);
            }}
          >
            Отменить
          </button>
        </div>
      )}
    </div>
  );
};
```

**Backend API (FastAPI):**
```python
# src/api/auth.py
import secrets
import qrcode
import io
import base64
from datetime import datetime, timedelta
import redis
import json

redis_client = redis.Redis(host='localhost', port=6379, db=0)

@router.post("/auth/telegram/generate-link-code")
async def generate_link_code(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Генерирует код для связывания Telegram аккаунта с веб-аккаунтом
    
    Returns:
        {
            "code": "ABC123XY",
            "qr_code": "data:image/png;base64,...",
            "expires_at": "2025-12-14T10:30:00Z",
            "bot_username": "pdf_check_auth_bot"
        }
    """
    # Проверяем, не связан ли уже аккаунт
    if current_user.telegram_id:
        raise HTTPException(
            status_code=400,
            detail="Telegram аккаунт уже связан"
        )
    
    # Генерируем уникальный код (8 символов: буквы и цифры)
    code = secrets.token_urlsafe(6).upper()[:8]  # Пример: ABC123XY
    
    # Время истечения (10 минут)
    expires_at = datetime.utcnow() + timedelta(minutes=10)
    
    # Сохраняем в Redis с TTL 10 минут
    code_data = {
        'user_id': current_user.id,
        'expires_at': expires_at.isoformat(),
        'created_at': datetime.utcnow().isoformat()
    }
    redis_client.setex(
        f"telegram_link:{code}",
        600,  # 10 минут в секундах
        json.dumps(code_data)
    )
    
    # Генерируем QR код
    qr_data = f"https://t.me/pdf_check_auth_bot?start=link_{code}"
    qr = qrcode.QRCode(version=1, box_size=10, border=5)
    qr.add_data(qr_data)
    qr.make(fit=True)
    
    img = qr.make_image(fill_color="black", back_color="white")
    buffer = io.BytesIO()
    img.save(buffer, format='PNG')
    buffer.seek(0)
    
    # Конвертируем в base64
    qr_base64 = base64.b64encode(buffer.read()).decode()
    qr_data_url = f"data:image/png;base64,{qr_base64}"
    
    return {
        "code": code,
        "qr_code": qr_data_url,
        "expires_at": expires_at.isoformat(),
        "bot_username": "pdf_check_auth_bot",
        "instructions": f"Отправьте боту команду: /link {code}"
    }
```

---

#### Шаг 2: Связывание через бота

**Команда:** `/link <код>` или `/start link_<код>` (через QR код)

**Что происходит:**
1. Пользователь отправляет боту `/link ABC123XY`
2. Бот получает код и Telegram ID пользователя
3. Бот отправляет POST запрос на `/api/v1/auth/telegram/link`
4. Backend проверяет код в Redis:
   - Существует ли код
   - Не истек ли срок действия
   - Не использован ли уже
5. Backend проверяет:
   - Не связан ли уже этот Telegram ID
   - Не связан ли уже веб-аккаунт
6. Backend связывает: обновляет `telegram_id` в таблице `users`
7. Backend удаляет код из Redis (одноразовый)
8. Backend возвращает информацию о пользователе
9. Бот отправляет подтверждение пользователю

**Реализация в боте:**
```python
# src/bot/handlers/command_handler.py
from telegram import Update
from telegram.ext import ContextTypes
import httpx
import logging

logger = logging.getLogger(__name__)
API_BASE_URL = os.getenv("API_BASE_URL", "http://localhost:8000")

async def link_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Обработка команды /link <код> для связывания с веб-аккаунтом
    """
    user = update.effective_user
    telegram_id = user.id
    
    # Проверяем аргументы
    if not context.args or len(context.args) == 0:
        await update.message.reply_text(
            "🔗 <b>Связывание с веб-аккаунтом</b>\n\n"
            "Для связывания вашего Telegram аккаунта с веб-интерфейсом:\n\n"
            "1️⃣ Зайдите в веб-интерфейс\n"
            "2️⃣ Перейдите в <b>Настройки → Telegram</b>\n"
            "3️⃣ Нажмите <b>\"Сгенерировать код связывания\"</b>\n"
            "4️⃣ Скопируйте код\n"
            "5️⃣ Отправьте боту команду: <code>/link &lt;код&gt;</code>\n\n"
            "<b>Пример:</b> <code>/link ABC123XY</code>\n\n"
            "💡 <i>Код действителен 10 минут</i>",
            parse_mode='HTML'
        )
        return
    
    link_code = context.args[0].upper().strip()
    
    # Проверяем формат кода (8 символов, буквы и цифры)
    if not link_code or len(link_code) != 8 or not link_code.isalnum():
        await update.message.reply_text(
            "❌ <b>Неверный формат кода</b>\n\n"
            "Код должен состоять из 8 символов (буквы и цифры).\n"
            "Пример: <code>ABC123XY</code>",
            parse_mode='HTML'
        )
        return
    
    # Отправляем запрос на backend
    try:
        async with httpx.AsyncClient() as client:
            response = await client.post(
                f"{API_BASE_URL}/api/v1/auth/telegram/link",
                json={
                    "code": link_code,
                    "telegram_id": telegram_id,
                    "telegram_username": user.username,
                    "telegram_first_name": user.first_name,
                    "telegram_last_name": user.last_name
                },
                timeout=10.0
            )
            
            if response.status_code == 200:
                data = response.json()
                
                # Успешное связывание
                await update.message.reply_text(
                    "✅ <b>Аккаунт успешно связан!</b>\n\n"
                    f"Ваш Telegram аккаунт связан с веб-аккаунтом.\n\n"
                    f"📧 <b>Email:</b> {data.get('email', 'N/A')}\n"
                    f"🏢 <b>Компания:</b> {data.get('company_name', 'N/A')}\n"
                    f"👤 <b>Роль:</b> {data.get('role', 'user')}\n\n"
                    "Теперь ваши документы и настройки синхронизированы между веб-интерфейсом и ботом.\n\n"
                    "Вы можете использовать команду /start для начала работы.",
                    parse_mode='HTML'
                )
                
                # Отправляем главное меню
                await send_main_menu(update, context)
                
            elif response.status_code == 404:
                await update.message.reply_text(
                    "❌ <b>Код не найден или истек срок действия</b>\n\n"
                    "Возможные причины:\n"
                    "• Код введен неверно\n"
                    "• Код истек (действителен 10 минут)\n"
                    "• Код уже был использован\n\n"
                    "Попробуйте сгенерировать новый код в веб-интерфейсе.",
                    parse_mode='HTML'
                )
                
            elif response.status_code == 400:
                error_data = response.json()
                error_msg = error_data.get('detail', 'Неизвестная ошибка')
                
                if 'already linked' in error_msg.lower():
                    await update.message.reply_text(
                        "⚠️ <b>Аккаунт уже связан</b>\n\n"
                        "Этот Telegram аккаунт уже связан с другим веб-аккаунтом.\n\n"
                        "Если это ваш аккаунт, вы можете использовать бота без повторного связывания.",
                        parse_mode='HTML'
                    )
                else:
                    await update.message.reply_text(
                        f"❌ <b>Ошибка связывания</b>\n\n{error_msg}",
                        parse_mode='HTML'
                    )
            else:
                await update.message.reply_text(
                    "❌ <b>Ошибка при связывании аккаунта</b>\n\n"
                    "Попробуйте позже или обратитесь в поддержку.",
                    parse_mode='HTML'
                )
                
    except httpx.TimeoutException:
        await update.message.reply_text(
            "⏱ <b>Превышено время ожидания</b>\n\n"
            "Попробуйте позже.",
            parse_mode='HTML'
        )
    except Exception as e:
        logger.error(f"Error linking account: {e}", exc_info=True)
        await update.message.reply_text(
            "❌ <b>Произошла ошибка</b>\n\n"
            "Попробуйте позже или обратитесь в поддержку.",
            parse_mode='HTML'
        )


async def start_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """
    Обработка команды /start с параметрами (из QR кода)
    """
    user = update.effective_user
    
    # Проверяем, есть ли параметр link_<код> (из QR кода)
    if context.args and len(context.args) > 0:
        start_param = context.args[0]
        if start_param.startswith('link_'):
            code = start_param.replace('link_', '').upper()
            # Используем ту же логику связывания
            context.args = [code]
            await link_command(update, context)
            return
    
    # Обычная команда /start
    # ... остальной код
```

**Backend API для связывания:**
```python
# src/api/auth.py
from pydantic import BaseModel
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
import redis
import json
from datetime import datetime

router = APIRouter()
redis_client = redis.Redis(host='localhost', port=6379, db=0)

class TelegramLinkRequest(BaseModel):
    code: str
    telegram_id: int
    telegram_username: str | None = None
    telegram_first_name: str | None = None
    telegram_last_name: str | None = None

@router.post("/auth/telegram/link")
async def link_telegram_account(
    request: TelegramLinkRequest,
    db: Session = Depends(get_db)
):
    """
    Связывает Telegram аккаунт с веб-аккаунтом по коду
    
    Request:
        {
            "code": "ABC123XY",
            "telegram_id": 123456789,
            "telegram_username": "username",
            "telegram_first_name": "Иван",
            "telegram_last_name": "Иванов"
        }
    
    Response:
        {
            "success": true,
            "user_id": 123,
            "email": "user@example.com",
            "company_name": "Компания",
            "role": "user"
        }
    """
    code = request.code.upper()
    
    # Получаем код из Redis
    code_data_raw = redis_client.get(f"telegram_link:{code}")
    if not code_data_raw:
        raise HTTPException(
            status_code=404,
            detail="Код не найден или истек срок действия"
        )
    
    code_info = json.loads(code_data_raw)
    
    # Проверяем срок действия
    expires_at = datetime.fromisoformat(code_info['expires_at'])
    if datetime.utcnow() > expires_at:
        redis_client.delete(f"telegram_link:{code}")
        raise HTTPException(
            status_code=404,
            detail="Код истек. Сгенерируйте новый код."
        )
    
    # Проверяем, не связан ли уже этот Telegram ID
    existing_user_by_telegram = db.query(User).filter(
        User.telegram_id == request.telegram_id
    ).first()
    
    if existing_user_by_telegram:
        raise HTTPException(
            status_code=400,
            detail="Этот Telegram аккаунт уже связан с другим веб-аккаунтом"
        )
    
    # Получаем пользователя из БД
    user = db.query(User).filter(
        User.id == code_info['user_id']
    ).first()
    
    if not user:
        raise HTTPException(
            status_code=404,
            detail="Пользователь не найден"
        )
    
    # Проверяем, не связан ли уже веб-аккаунт
    if user.telegram_id is not None:
        raise HTTPException(
            status_code=400,
            detail="Веб-аккаунт уже связан с другим Telegram аккаунтом"
        )
    
    # Связываем аккаунты
    user.telegram_id = request.telegram_id
    if request.telegram_username:
        user.telegram_username = request.telegram_username
    if request.telegram_first_name:
        user.telegram_first_name = request.telegram_first_name
    if request.telegram_last_name:
        user.telegram_last_name = request.telegram_last_name
    
    db.commit()
    
    # Удаляем код из Redis (одноразовый)
    redis_client.delete(f"telegram_link:{code}")
    
    # Получаем компанию для ответа
    company = db.query(Company).filter(Company.id == user.company_id).first()
    
    # Логируем успешное связывание
    logger.info(
        f"Telegram account linked: telegram_id={request.telegram_id}, "
        f"user_id={user.id}, email={user.email}"
    )
    
    return {
        "success": True,
        "user_id": user.id,
        "email": user.email,
        "company_name": company.name if company else None,
        "role": user.role
    }
```

---

#### Шаг 3: Проверка статуса связывания

**Команда:** `/link_status` - проверка статуса связывания

```python
async def link_status_command(update: Update, context: ContextTypes.DEFAULT_TYPE):
    """Показывает статус связывания с веб-аккаунтом"""
    user = update.effective_user
    telegram_id = user.id
    
    try:
        async with httpx.AsyncClient() as client:
            response = await client.get(
                f"{API_BASE_URL}/api/v1/auth/telegram/status",
                params={"telegram_id": telegram_id},
                timeout=5.0
            )
            
            if response.status_code == 200:
                data = response.json()
                
                if data.get('linked'):
                    await update.message.reply_text(
                        "✅ <b>Аккаунт связан</b>\n\n"
                        f"📧 Email: {data.get('email')}\n"
                        f"🏢 Компания: {data.get('company_name')}\n"
                        f"👤 Роль: {data.get('role')}\n\n"
                        "Ваши данные синхронизированы между веб-интерфейсом и ботом.",
                        parse_mode='HTML'
                    )
                else:
                    await update.message.reply_text(
                        "⚠️ <b>Аккаунт не связан</b>\n\n"
                        "Используйте команду /link для связывания с веб-аккаунтом.",
                        parse_mode='HTML'
                    )
    except Exception as e:
        logger.error(f"Error checking link status: {e}")
        await update.message.reply_text("❌ Ошибка при проверке статуса")
```

**Backend API:**
```python
@router.get("/auth/telegram/status")
async def get_telegram_link_status(
    telegram_id: int,
    db: Session = Depends(get_db)
):
    """Проверяет статус связывания Telegram аккаунта"""
    user = db.query(User).filter(
        User.telegram_id == telegram_id
    ).first()
    
    if not user:
        return {
            "linked": False,
            "message": "Telegram аккаунт не связан"
        }
    
    company = db.query(Company).filter(Company.id == user.company_id).first()
    
    return {
        "linked": True,
        "user_id": user.id,
        "email": user.email,
        "company_name": company.name if company else None,
        "role": user.role
    }
```

---

#### Безопасность:

**Меры защиты:**
1. ✅ **Срок действия кода:** 10 минут (TTL в Redis)
2. ✅ **Одноразовость:** код удаляется после использования
3. ✅ **Проверка формата:** код должен быть 8 символов (буквы и цифры)
4. ✅ **Защита от дублирования:** один Telegram ID может быть связан только с одним веб-аккаунтом
5. ✅ **Проверка веб-аккаунта:** веб-аккаунт может быть связан только с одним Telegram ID
6. ✅ **Логирование:** все попытки связывания логируются

**Хранение кодов:**
- **Development:** в памяти (словарь)
- **Production:** в Redis с TTL 10 минут

```python
# Production вариант с Redis
import redis
import json
from datetime import datetime, timedelta

redis_client = redis.Redis(host='localhost', port=6379, db=0)

def generate_link_code_redis(user_id: int) -> str:
    """Генерирует код и сохраняет в Redis"""
    code = secrets.token_urlsafe(6).upper()[:8]
    
    code_data = {
        'user_id': user_id,
        'created_at': datetime.utcnow().isoformat(),
        'expires_at': (datetime.utcnow() + timedelta(minutes=10)).isoformat()
    }
    
    # Сохраняем в Redis с TTL 10 минут
    redis_client.setex(
        f"telegram_link:{code}",
        600,  # 10 минут в секундах
        json.dumps(code_data)
    )
    
    return code

def verify_link_code_redis(code: str) -> dict | None:
    """Проверяет код в Redis"""
    data = redis_client.get(f"telegram_link:{code}")
    if data:
        return json.loads(data)
    return None

def mark_code_as_used_redis(code: str):
    """Удаляет код после использования"""
    redis_client.delete(f"telegram_link:{code}")
```

---

#### Резюме процесса:

**1. Веб-интерфейс:**
- Пользователь генерирует код
- Код отображается + QR код
- Код действителен 10 минут

**2. Telegram бот:**
- Пользователь отправляет `/link ABC123XY`
- Бот проверяет код через API
- При успехе - аккаунты связаны

**3. Backend:**
- Генерирует уникальный код
- Проверяет код при связывании
- Связывает Telegram ID с веб-аккаунтом
- Логирует все действия

**API endpoints:**
```
POST /api/v1/auth/telegram/generate-link-code
  Response: { 
    code: "ABC123XY", 
    qr_code: "data:image/png;base64,...", 
    expires_at: "2025-12-14T10:30:00Z" 
  }

POST /api/v1/auth/telegram/link
  Request: { 
    code: "ABC123XY", 
    telegram_id: 123456789,
    telegram_username: "username",
    telegram_first_name: "Иван"
  }
  Response: { 
    success: true, 
    user_id: 123, 
    email: "user@example.com",
    company_name: "Компания",
    role: "user" 
  }

GET /api/v1/auth/telegram/status?telegram_id=123456789
  Response: { 
    linked: true, 
    email: "user@example.com",
    company_name: "Компания",
    role: "user" 
  }
```

---

**Следующий шаг:** Развертывание (Deployment) - пункт 4.

## 📋 Общий процесс регистрации и связывания аккаунтов

### Концепция

**Важно:** Регистрация может происходить **как через веб-интерфейс, так и через Telegram бот**. Порядок не важен - аккаунты можно связать в любой момент.

**Единая таблица пользователей:**
- Все пользователи хранятся в одной таблице `users`
- Пользователь может иметь только веб-аккаунт, только бот-аккаунт, или оба (связанные)
- При связывании аккаунты объединяются в один

---

### Сценарий 1: Регистрация через веб-интерфейс (первичная)

**Процесс:**
1. Пользователь заходит на веб-сайт
2. Нажимает "Зарегистрироваться"
3. Заполняет форму: email, пароль, имя, компания
4. Backend создает пользователя в БД:
   - `email` = введенный email
   - `password_hash` = хеш пароля
   - `telegram_id` = NULL (пока не связан)
   - `role` = 'user' (стандартная роль)
5. Пользователь может сразу использовать веб-интерфейс
6. **Опционально:** Пользователь может связать Telegram бот позже через `/link <код>`

**Backend API:**
```python
# src/api/auth.py
@router.post("/auth/register")
async def register(request: RegisterRequest, db: Session = Depends(get_db)):
    """Регистрация через веб"""
    # Проверка существования email
    existing_user = db.query(User).filter(User.email == request.email).first()
    if existing_user:
        raise HTTPException(status_code=400, detail="Email уже зарегистрирован")
    
    # Создание или поиск компании
    company = db.query(Company).filter(Company.name == request.company_name).first()
    if not company:
        company = Company(name=request.company_name)
        db.add(company)
        db.commit()
    
    # Создание пользователя
    password_hash = hash_password(request.password)
    user = User(
        email=request.email,
        password_hash=password_hash,
        first_name=request.first_name,
        company_id=company.id,
        role='user',
        telegram_id=None  # Пока не связан
    )
    db.add(user)
    db.commit()
    
    return {"user_id": user.id, "email": user.email, "role": user.role}
```

---

### Сценарий 2: Регистрация через Telegram бот (первичная)

**Процесс:**
1. Пользователь находит бота в Telegram (`@pdf_check_auth_bot`)
2. Отправляет команду `/start` или `/register`
3. Бот проверяет, зарегистрирован ли пользователь (по `telegram_id`)
4. Если нет - запускается процесс регистрации:
   - Запрос названия компании
   - Запрос имени пользователя
   - Создание компании в БД (если не существует)
   - Создание пользователя с `telegram_id`, но без `email` и `password_hash`
5. Пользователь может сразу использовать бот
6. **Опционально:** Пользователь может зарегистрироваться в вебе и связать аккаунты через `/link <код>`

**Backend API:**
```python
# src/api/auth.py
@router.post("/auth/register/telegram")
async def register_telegram(request: TelegramRegisterRequest, db: Session = Depends(get_db)):
    """Регистрация через Telegram бот"""
    # Проверяем, не зарегистрирован ли уже
    existing_user = db.query(User).filter(User.telegram_id == request.telegram_id).first()
    if existing_user:
        raise HTTPException(status_code=400, detail="Пользователь уже зарегистрирован")
    
    # Создание или поиск компании
    company = db.query(Company).filter(Company.name == request.company_name).first()
    if not company:
        company = Company(name=request.company_name)
        db.add(company)
        db.commit()
    
    # Создание пользователя
    user = User(
        telegram_id=request.telegram_id,
        telegram_username=request.telegram_username,
        telegram_first_name=request.telegram_first_name,
        first_name=request.telegram_first_name or "Пользователь",
        company_id=company.id,
        role='user',
        email=None,  # Пока нет email
        password_hash=None  # Пока нет пароля
    )
    db.add(user)
    db.commit()
    
    return {"user_id": user.id, "company_name": company.name, "role": user.role}
```

---

### Связывание аккаунтов между вебом и ботом

**Когда нужно связывание:**
- Пользователь зарегистрирован в вебе → хочет использовать бот
- Пользователь зарегистрирован в боте → хочет использовать веб-интерфейс

#### Вариант A: Веб → Бот (пользователь уже в вебе)

**Шаги:**
1. Пользователь зарегистрирован в вебе (есть `email`, `password_hash`, `telegram_id` = NULL)
2. Пользователь заходит в веб-интерфейс (авторизован)
3. Переходит в **Настройки → Telegram**
4. Генерирует код связывания
5. Открывает бота в Telegram → `/link ABC123XY`
6. Backend связывает `telegram_id` с существующим пользователем
7. **Результат:** Один пользователь, связаны веб и бот

#### Вариант B: Бот → Веб (пользователь уже в боте)

**Шаги:**
1. Пользователь зарегистрирован в боте (есть `telegram_id`, нет `email`)
2. Пользователь регистрируется в вебе (создается новый пользователь с email)
3. После регистрации авторизуется в вебе
4. Переходит в **Настройки → Telegram** → генерирует код
5. Открывает бота → `/link ABC123XY`
6. **Важно:** Backend проверяет, есть ли уже пользователь с этим `telegram_id`
7. Если есть - происходит **объединение аккаунтов**:
   - Данные из веб-аккаунта (email, password_hash) переносятся в бот-аккаунт
   - Документы и другие данные переносятся
   - Дубликат веб-пользователя удаляется
8. **Результат:** Один пользователь, связаны веб и бот

---

### Логика объединения аккаунтов при связывании

**Backend API при связывании:**
```python
# src/api/auth.py
@router.post("/auth/telegram/link")
async def link_telegram_account(request: TelegramLinkRequest, db: Session = Depends(get_db)):
    """Связывает Telegram аккаунт с веб-аккаунтом"""
    code = request.code.upper()
    
    # Получаем код из Redis
    code_data = redis_client.get(f"telegram_link:{code}")
    if not code_data:
        raise HTTPException(status_code=404, detail="Код не найден или истек")
    
    code_info = json.loads(code_data)
    
    # Получаем веб-пользователя (тот, кто сгенерировал код)
    web_user = db.query(User).filter(User.id == code_info['user_id']).first()
    
    # Проверяем, есть ли уже пользователь с этим telegram_id
    telegram_user = db.query(User).filter(User.telegram_id == request.telegram_id).first()
    
    if telegram_user:
        # СЛУЧАЙ: Пользователь уже зарегистрирован в боте
        # Объединяем аккаунты
        
        # Переносим данные из веб-аккаунта в бот-аккаунт
        telegram_user.email = web_user.email
        telegram_user.password_hash = web_user.password_hash
        telegram_user.first_name = web_user.first_name or telegram_user.first_name
        
        # Переносим документы
        db.query(Document).filter(Document.user_id == web_user.id).update({
            Document.user_id: telegram_user.id
        })
        
        # Удаляем дубликат веб-пользователя
        db.delete(web_user)
        db.commit()
        
        user = telegram_user
    else:
        # СЛУЧАЙ: Пользователь НЕ зарегистрирован в боте
        # Просто связываем веб-аккаунт с Telegram ID
        
        web_user.telegram_id = request.telegram_id
        web_user.telegram_username = request.telegram_username
        web_user.telegram_first_name = request.telegram_first_name
        db.commit()
        
        user = web_user
    
    # Удаляем код из Redis (одноразовый)
    redis_client.delete(f"telegram_link:{code}")
    
    return {
        "success": True,
        "user_id": user.id,
        "email": user.email,
        "company_name": company.name,
        "role": user.role,
        "merged": telegram_user is not None
    }
```

---

### Единая таблица пользователей

**Структура:**
```sql
CREATE TABLE users (
    id SERIAL PRIMARY KEY,
    -- Веб-аккаунт (может быть NULL если регистрация только через бот)
    email VARCHAR(255) UNIQUE,
    password_hash VARCHAR(255),
    -- Telegram аккаунт (может быть NULL если регистрация только через веб)
    telegram_id BIGINT UNIQUE,
    telegram_username VARCHAR(255),
    telegram_first_name VARCHAR(255),
    -- Общие данные
    first_name VARCHAR(255),
    company_id INTEGER NOT NULL REFERENCES companies(id),
    role VARCHAR(20) DEFAULT 'user',
    created_at TIMESTAMP DEFAULT NOW()
);
```

**Варианты состояния:**
1. **Только веб:** `email` ≠ NULL, `telegram_id` = NULL
2. **Только бот:** `telegram_id` ≠ NULL, `email` = NULL
3. **Связаны:** `email` ≠ NULL И `telegram_id` ≠ NULL

---

### Резюме процессов

**Регистрация:**
- ✅ Можно начать с веба или с бота
- ✅ Порядок не важен
- ✅ Стандартная роль `user` по умолчанию

**Связывание:**
- ✅ Можно связать в любой момент
- ✅ Код генерируется в вебе (требуется авторизация)
- ✅ Связывание происходит через бота (`/link <код>`)
- ✅ При связывании бот → веб происходит объединение аккаунтов
- ✅ Один пользователь = один аккаунт (веб + бот)

**Единая БД:**
- ✅ Все пользователи в одной таблице `users`
- ✅ Данные синхронизированы автоматически

---

