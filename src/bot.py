# bot.py
from src.utils.logging_config import get_logger, setup_logging
import json
import os
import time
from collections import defaultdict, deque
from typing import Dict, Any, Optional

# Настройка логирования
import sys
from pathlib import Path

import bcrypt
from src.ml.active_learning import get_uncertain_checks, should_notify_admin
from src.middleware.security import security_middleware
from src.utils.user_friendly_errors import get_user_friendly_error, should_retry_operation
from src.tasks.pdf_processing import process_pdf_with_progress
from src.tasks.notifications import send_processing_complete_notification

# from src.utils.bank_templates_manager import add_new_bank, load_known_banks
from src.ml.adaptive_learning import check_and_retrain, start_background_monitoring
from src.parsers.advanced_parser import extract_features_and_verdicts
from src.integrations.storage import (
    append_row,
    create_company_resources,
    save_file,
)
from telegram import InlineKeyboardButton, InlineKeyboardMarkup, Update
from telegram.ext import (
    Application,
    CallbackContext,
    CallbackQueryHandler,
    CommandHandler,
    ConversationHandler,
    MessageHandler,
    PicklePersistence,
    filters,
)

# Импорт новых UX модулей
from src.bot.ui.keyboards import create_main_menu_keyboard, create_help_keyboard, create_after_upload_keyboard
from src.bot.handlers.callback_handler import handle_callback_query
from src.bot.ui.contextual_tips import (
    send_contextual_tip, send_first_upload_tip, send_after_upload_tip,
    send_result_tip, send_error_tip, send_improvement_tip
)
from src.bot.ui.error_keyboards import send_user_friendly_error, create_error_help_keyboard
from src.gamification.achievements import check_user_achievements, send_achievement_notification
from src.services.achievements_service import (
    check_and_award_achievements, get_achievement_progress,
    get_user_achievements, calculate_user_stats
)
from src.bot.ui.quick_replies import (
    create_faq_keyboard, create_category_keyboard, create_search_keyboard,
    get_faq_answer, format_faq_message, get_faq_categories
)
from src.bot.ui.statistics import (
    calculate_user_statistics, calculate_company_statistics,
    get_leaderboard, get_trends, get_comparison_data,
    format_statistics_message, create_statistics_keyboard
)
from src.services.rating_service import (
    calculate_user_rating, calculate_company_rating,
    get_user_leaderboard, get_company_leaderboard,
    format_rating_message, format_company_rating_message,
    RatingMetrics
)

from src.config import (
    ADMIN_NOTIFICATION_THRESHOLD,
    SUPER_ADMIN_TELEGRAM_ID,
    TELEGRAM_TOKEN,
    UPLOADS_DIR,
)
from src.db import (
    add_user,
    create_company,
    get_all_labeled,
    get_company_admin,
    get_company_by_id,
    get_company_by_name,
    get_company_checks,
    get_company_statistics,
    get_user_by_telegram,
    get_user_checks,
    get_user_checks_compat,
    init_db,
    log_prediction,
    save_check,
    set_check_label,
    set_company_admin,
    update_notification_settings,
)

sys.path.append("src")

# Инициализируем централизованное логирование
setup_logging(
    log_file="logs/bot.log",
    max_bytes=10 * 1024 * 1024,
    backup_count=5)
logger = get_logger(__name__)

(
    ASK_FIRST,
    ASK_LAST,
    ASK_COMPANY,
    ASK_PASSWORD_NEW,
    ASK_PASSWORD_EXIST,
    AWAIT_BANK,
    ASK_NEW_COMPANY,
    ASK_NEW_PASSWORD,
    ASK_NEW_COMPANY_NAME,
    ASK_NEW_COMPANY_PASSWORD,
) = range(10)

# Avoid performing heavy side-effects (DB init / dir creation) at import time.
# These are now done in `main()` to prevent unexpected actions on import.

# Rate limiting storage
_user_requests = defaultdict(lambda: deque())
_MAX_REQUESTS_PER_MINUTE = 10


def check_rate_limit(user_id: int) -> bool:
    """
    Check if user has exceeded rate limit

    Args:
        user_id: Telegram user ID

    Returns:
        True if within limits, False if exceeded
    """
    now = time.time()
    user_requests = _user_requests[user_id]

    # Remove old requests (older than 1 minute)
    while user_requests and now - user_requests[0] > 60:
        user_requests.popleft()

    # Check if limit exceeded
    if len(user_requests) >= _MAX_REQUESTS_PER_MINUTE:
        return False

    # Add current request
    user_requests.append(now)
    return True


def hash_password(password: str) -> str:
    salt = bcrypt.gensalt()
    return bcrypt.hashpw(password.encode("utf-8"), salt).decode("utf-8")


def check_password(password: str, hashed: str) -> bool:
    return bcrypt.checkpw(password.encode("utf-8"), hashed.encode("utf-8"))


def _bot_access_denied_text(telegram_id: int) -> str:
    return (
        "У вас нет доступа к боту.\n\n"
        "Для его получения отправьте этот ID администратору "
        "(он привяжет его к вашему аккаунту в веб-интерфейсе):\n\n"
        f"<code>{telegram_id}</code>"
    )


def start(update: Update, context: CallbackContext):
    # Check rate limit
    user_id = update.effective_user.id
    if not check_rate_limit(user_id):
        update.message.reply_text(
            "⏰ Слишком много запросов. Подождите минуту и попробуйте снова."
        )
        return

    # Проверяем, зарегистрирован ли пользователь
    user = get_user_by_telegram(update.effective_user.id)
    if user:
        company = get_company_by_id(user["company_id"])
        welcome_back_message = (
            f"👋 <b>Добро пожаловать обратно, {user['first_name']}!</b>\n\n"
            f"🏢 <b>Компания:</b> {company['name']}\n\n"
            "<b>Выберите действие из меню ниже:</b>"
        )
        update.message.reply_text(
            welcome_back_message, 
            parse_mode='HTML',
            reply_markup=create_main_menu_keyboard()
        )
    else:
        tid = update.effective_user.id
        update.message.reply_text(_bot_access_denied_text(tid), parse_mode="HTML")


def register_start(update: Update, context: CallbackContext):
    """Регистрация через бота отключена: доступ только после привязки telegram_id админом."""
    tid = update.effective_user.id
    if get_user_by_telegram(tid):
        update.message.reply_text(
            "Вы уже есть в системе. Откройте меню: /start",
            parse_mode="HTML",
        )
        return ConversationHandler.END
    update.message.reply_text(_bot_access_denied_text(tid), parse_mode="HTML")
    return ConversationHandler.END


def register_first(update: Update, context: CallbackContext):
    first_name = update.message.text.strip()

    # Validate first name
    if not first_name or len(first_name) < 1:
        send_user_friendly_error(update, context, "validation_error", 
                                "Имя не может быть пустым. Попробуйте еще раз:")
        return ASK_FIRST

    if len(first_name) > 50:
        send_user_friendly_error(update, context, "validation_error", 
                                "Имя слишком длинное. Максимум 50 символов:")
        return ASK_FIRST

    # Sanitize input
    import re
    if not re.match(r'^[a-zA-Zа-яА-Я\s\-\.]+$', first_name):
        send_user_friendly_error(update, context, "validation_error", 
                                "Имя содержит недопустимые символы. Используйте только буквы:")
        return ASK_FIRST

    context.user_data["first_name"] = first_name
    
    next_step_message = f"""
✅ <b>Отлично, {first_name}!</b>

Теперь введите вашу фамилию:
    """.strip()
    update.message.reply_text(next_step_message, parse_mode='HTML')
    return ASK_LAST


def register_last(update: Update, context: CallbackContext):
    last_name = update.message.text.strip()

    # Validate last name
    if not last_name or len(last_name) < 1:
        update.message.reply_text(
            "❌ Фамилия не может быть пустой. Попробуйте еще раз:")
        return ASK_LAST

    if len(last_name) > 50:
        update.message.reply_text(
            "❌ Фамилия слишком длинная. Максимум 50 символов:")
        return ASK_LAST

    # Sanitize input
    import re
    if not re.match(r'^[a-zA-Zа-яА-Я\s\-\.]+$', last_name):
        update.message.reply_text(
            "❌ Фамилия содержит недопустимые символы. Используйте только буквы:")
        return ASK_LAST

    context.user_data["last_name"] = last_name
    update.message.reply_text("Название компании (точно):")
    return ASK_COMPANY


def register_company(update: Update, context: CallbackContext):
    company = update.message.text.strip()

    # Validate company name
    if not company or len(company) < 2:
        update.message.reply_text(
            "❌ Название компании должно содержать минимум 2 символа:")
        return ASK_COMPANY

    if len(company) > 100:
        update.message.reply_text(
            "❌ Название компании слишком длинное. Максимум 100 символов:")
        return ASK_COMPANY

    # Sanitize input
    import re
    if not re.match(r'^[a-zA-Zа-яА-Я0-9\s\-_\.]+$', company):
        update.message.reply_text(
            "❌ Название компании содержит недопустимые символы:")
        return ASK_COMPANY

    context.user_data["company"] = company
    existing = get_company_by_name(company)
    if existing:
        update.message.reply_text(
            "Компания уже зарегистрирована. Введите пароль компании, чтобы подключиться:"
        )
        return ASK_PASSWORD_EXIST
    else:
        update.message.reply_text(
            "Новая компания. Введите пароль для компании (коллеги будут использовать его):"
        )
        return ASK_PASSWORD_NEW


def register_password_new(update: Update, context: CallbackContext):
    password = update.message.text.strip()
    company = context.user_data["company"]
    try:
        csv_file_path, pdf_folder_path = create_company_resources(company)
    except Exception as e:
        update.message.reply_text(f"Ошибка при создании ресурсов: {e}")
        return ConversationHandler.END

    phash = hash_password(password)
    cid = create_company(company, phash, csv_file_path, pdf_folder_path)
    user = update.message.from_user
    user_record = add_user(
        user.id,
        context.user_data["first_name"],
        context.user_data["last_name"],
        cid)

    # Set first user as company admin
    if user_record:
        set_company_admin(user_record["id"], is_admin=True)

    update.message.reply_text(
        f"✅ Компания создана!\n📊 CSV файл: {csv_file_path}\n💾 Данные сохраняются локально в CSV формате\n🌐 Просмотр: http://localhost:5050/company-dashboard")
    
    # Проверяем и награждаем достижения
    try:
        new_achievements = check_and_award_achievements(user.id)
        if new_achievements:
            from src.gamification.achievements import achievement_system
            for achievement_id in new_achievements:
                achievement = achievement_system.get_achievement_by_id(achievement_id)
                if achievement:
                    send_achievement_notification(update, context, achievement)
    except Exception as e:
        logger.error(f"Error checking achievements: {e}")

    return ConversationHandler.END


def register_password_exist(update: Update, context: CallbackContext):
    password = update.message.text.strip()
    company = context.user_data["company"]
    user_id = update.message.from_user.id
    
    # Проверка безопасности
    allowed, error_msg = security_middleware.check_brute_force(user_id)
    if not allowed:
        send_user_friendly_error(update, context, "authentication_error", error_msg)
        return ConversationHandler.END
    
    existing = get_company_by_name(company)
    if not existing:
        send_user_friendly_error(update, context, "authentication_error", 
                                "Компания не найдена. Проверьте правильность названия.")
        return ConversationHandler.END
    if check_password(password, existing["password_hash"]):
        # Успешная аутентификация - очищаем неудачные попытки
        security_middleware.record_successful_attempt(user_id)
        
        user = update.message.from_user
        user_record = add_user(
            user.id,
            context.user_data["first_name"],
            context.user_data["last_name"],
            existing["id"],
        )

        # Check if company has admin, if not, set current user as admin
        admin = get_company_admin(existing["id"])
        if not admin and user_record:
            set_company_admin(user_record["id"], is_admin=True)

        update.message.reply_text(
            f"✅ Успешно подключены. CSV файл: {existing.get('csv_file_path', 'Не настроен')}")
        
        # Проверяем и награждаем достижения
        try:
            new_achievements = check_and_award_achievements(user.id)
            if new_achievements:
                from src.gamification.achievements import achievement_system
                for achievement_id in new_achievements:
                    achievement = achievement_system.get_achievement_by_id(achievement_id)
                    if achievement:
                        send_achievement_notification(update, context, achievement)
        except Exception as e:
            logger.error(f"Error checking achievements: {e}")
    else:
        # Неудачная попытка - записываем для защиты от брутфорса
        security_middleware.record_failed_attempt(user_id)
        update.message.reply_text("❌ Неверный пароль.")
    return ConversationHandler.END


def cancel_register(update: Update, context: CallbackContext):
    update.message.reply_text("Регистрация отменена.")
    return ConversationHandler.END


def send_processing_result(user_id: int, result: Dict[str, Any]) -> bool:
    """
    Отправка результатов обработки пользователю
    
    Args:
        user_id: ID пользователя в Telegram
        result: Результаты обработки
        
    Returns:
        bool: True если сообщение отправлено
    """
    from src.bot.ptb_sync_compat import ensure_ptb_v20_sync_compatibility

    ensure_ptb_v20_sync_compatibility()
    try:
        from telegram import Bot
        from src.config import TELEGRAM_TOKEN
        
        bot = Bot(token=TELEGRAM_TOKEN)
        
        if result.get('success', False):
            # Форматируем успешный результат
            authenticity = result.get('authenticity', 'Неизвестно')
            probability = result.get('probability', 0.0)
            model_used = result.get('model_used', 'Неизвестно')
            
            if authenticity == 'Original':
                emoji = '✅'
                status = 'Оригинальный'
            elif authenticity == 'Fake':
                emoji = '❌'
                status = 'Поддельный'
            else:
                emoji = '⚠️'
                status = 'Подозрительный'
            
            message = f"""
{emoji} <b>Анализ чека завершен</b>

📊 <b>Результат:</b> {status}
🎯 <b>Вероятность:</b> {probability:.1%}
🔍 <b>Модель:</b> {model_used}
⏱️ <b>Время обработки:</b> {result.get('processing_time', 0):.1f}с
            """.strip()
        else:
            # Форматируем ошибку
            error_msg = result.get('user_friendly_error', 'Произошла ошибка при обработке')
            message = f"""
❌ <b>Ошибка обработки</b>

{error_msg}

💡 Попробуйте загрузить файл еще раз
            """.strip()
        
        import asyncio

        asyncio.run(
            bot.send_message(
                chat_id=user_id,
                text=message,
                parse_mode="HTML",
                reply_markup=(
                    create_after_upload_keyboard()
                    if result.get("success", False)
                    else create_main_menu_keyboard()
                ),
            )
        )

        logger.info(f"Processing result sent to user {user_id}")
        return True
        
    except Exception as e:
        logger.error(f"Failed to send processing result to user {user_id}: {e}")
        return False


def send_message_to_user(user_id: int, message: str, parse_mode: str = 'HTML') -> bool:
    """
    Отправка сообщения пользователю
    
    Args:
        user_id: ID пользователя в Telegram
        message: Текст сообщения
        parse_mode: Режим парсинга
        
    Returns:
        bool: True если сообщение отправлено
    """
    from src.bot.ptb_sync_compat import ensure_ptb_v20_sync_compatibility

    ensure_ptb_v20_sync_compatibility()
    try:
        from telegram import Bot
        from src.config import TELEGRAM_TOKEN
        
        bot = Bot(token=TELEGRAM_TOKEN)
        import asyncio

        asyncio.run(
            bot.send_message(
                chat_id=user_id,
                text=message,
                parse_mode=parse_mode,
            )
        )

        return True

    except Exception as e:
        logger.error(f"Failed to send message to user {user_id}: {e}")
        return False


def change_company_start(update: Update, context: CallbackContext):
    """Начинает процесс смены компании"""
    user = get_user_by_telegram(update.effective_user.id)
    if not user:
        update.message.reply_text(
            "❌ Вы не зарегистрированы. Используйте /register для регистрации."
        )
        return ConversationHandler.END

    current_company = get_company_by_id(user["company_id"])
    update.message.reply_text(
        f"🏢 Текущая компания: {
            current_company['name']}\n\nВведите название новой компании:")
    return ASK_NEW_COMPANY


def change_company_name(update: Update, context: CallbackContext):
    """Обрабатывает ввод названия новой компании"""
    company_name = update.message.text.strip()
    context.user_data["new_company"] = company_name

    # Проверяем, существует ли компания
    company = get_company_by_name(company_name)
    if company:
        update.message.reply_text(
            f"✅ Компания '{company_name}' найдена. Введите пароль для входа в компанию:")
        return ASK_NEW_PASSWORD
    else:
        update.message.reply_text(
            f"❌ Компания '{company_name}' не найдена. Проверьте название или создайте новую компанию через /register."
        )
        return ConversationHandler.END


def change_company_password(update: Update, context: CallbackContext):
    """Обрабатывает ввод пароля для новой компании"""
    password = update.message.text.strip()
    company_name = context.user_data["new_company"]

    # Получаем компанию
    company = get_company_by_name(company_name)
    if not company:
        update.message.reply_text("❌ Компания не найдена.")
        return ConversationHandler.END

    # Проверяем пароль
    if not check_password(password, company["password_hash"]):
        update.message.reply_text(
            "❌ Неверный пароль. Попробуйте еще раз или используйте /change_company для выбора другой компании."
        )
        return ConversationHandler.END

    # Обновляем компанию пользователя
    from src.db import update_user_company

    update_user_company(update.effective_user.id, company["id"])

    update.message.reply_text(
        f"✅ Отлично! Теперь вы работаете в компании '{company_name}'.\n\n📊 Данные компании:\n• CSV файл: {
            company.get(
                'csv_file_path',
                'Не настроен')}\n• Папка: {
            company.get(
                'pdf_folder_path',
                'Не настроена')}")

    return ConversationHandler.END


def cancel_change_company(update: Update, context: CallbackContext):
    """Отменяет смену компании"""
    update.message.reply_text("❌ Смена компании отменена.")
    return ConversationHandler.END


def create_company_start(update: Update, context: CallbackContext):
    """Начинает процесс создания новой компании для зарегистрированного пользователя"""
    user = get_user_by_telegram(update.effective_user.id)
    if not user:
        update.message.reply_text(
            "❌ Вы не зарегистрированы. Используйте /register для регистрации."
        )
        return ConversationHandler.END

    current_company = get_company_by_id(user["company_id"])
    update.message.reply_text(
        f"🏢 Текущая компания: {
            current_company['name']}\n\n🏗️ Создание новой компании:\nВведите название новой компании:")
    return ASK_NEW_COMPANY_NAME


def create_company_name(update: Update, context: CallbackContext):
    """Обрабатывает ввод названия новой компании"""
    company_name = update.message.text.strip()
    context.user_data["new_company_name"] = company_name

    # Проверяем, не существует ли уже такая компания
    existing_company = get_company_by_name(company_name)
    if existing_company:
        update.message.reply_text(
            f"❌ Компания '{company_name}' уже существует. Используйте /change_company для перехода в существующую компанию или введите другое название:"
        )
        return ASK_NEW_COMPANY_NAME

    update.message.reply_text(
        f"✅ Название '{company_name}' свободно.\n\n🔐 Введите пароль для новой компании:")
    return ASK_NEW_COMPANY_PASSWORD


def create_company_password(update: Update, context: CallbackContext):
    """Обрабатывает ввод пароля для новой компании"""
    password = update.message.text.strip()
    company_name = context.user_data["new_company_name"]

    if len(password) < 8:
        update.message.reply_text(
            "❌ Пароль должен содержать минимум 8 символов, включая заглавные буквы, цифры и спецсимволы. Попробуйте еще раз:"
        )
        return ASK_NEW_COMPANY_PASSWORD

    # Создаем новую компанию
    try:
        csv_file_path, pdf_folder_path = create_company_resources(company_name)
        phash = hash_password(password)
        cid = create_company(company_name, phash, csv_file_path, pdf_folder_path)

        # Обновляем компанию пользователя
        from src.db import update_user_company

        update_user_company(update.effective_user.id, cid)

        # Формируем ответ
        result_text = f"🎉 Компания '{company_name}' создана успешно!\n\n"
        result_text += f"👤 Вы назначены администратором\n"

        result_text += f"📊 CSV файл: {csv_file_path}\n"
        result_text += f"💾 Данные сохраняются локально в CSV формате\n"
        result_text += f"🌐 Просмотр: http://localhost:5050/company-dashboard"

        update.message.reply_text(result_text)

    except Exception as e:
        logger.error(f"Ошибка создания компании: {e}")
        update.message.reply_text(f"❌ Ошибка создания компании: {e}")

    return ConversationHandler.END


def cancel_create_company(update: Update, context: CallbackContext):
    """Отменяет создание компании"""
    update.message.reply_text("❌ Создание компании отменено.")
    return ConversationHandler.END


def get_user_and_company(update: Update):
    user = update.message.from_user
    u = get_user_by_telegram(user.id)
    if not u:
        logger.warning(f"User not found: telegram_id={user.id}")
        return None, None
    comp = get_company_by_id(u["company_id"])
    if not comp:
        logger.warning(f"Company not found: company_id={u['company_id']}, user_id={user.id}")
        return None, None
    return u, comp


def handle_document(update: Update, context: CallbackContext):
    # Check rate limit
    user_id = update.effective_user.id
    if not check_rate_limit(user_id):
        update.message.reply_text(
            "⏰ Слишком много запросов. Подождите минуту и попробуйте снова."
        )
        return

    doc = update.message.document
    if not doc:
        update.message.reply_text("Пришлите PDF файл.")
        return
    if doc.mime_type not in ["application/pdf", "application/octet-stream"]:
        send_user_friendly_error(update, context, "invalid_pdf")
        return

    # Validate file size (max 10MB)
    MAX_FILE_SIZE = 10 * 1024 * 1024  # 10MB
    if doc.file_size and doc.file_size > MAX_FILE_SIZE:
        send_user_friendly_error(update, context, "file_too_large")
        return
    u, comp = get_user_and_company(update)
    if not u or not comp:
        tid = update.effective_user.id
        send_user_friendly_error(
            update,
            context,
            "authentication_error",
            "Нет доступа к боту. Отправьте администратору ваш Telegram ID:\n"
            f"{tid}\n"
            "После привязки в веб-интерфейсе используйте /start.",
        )
        return
    
    # Проверяем, первая ли это загрузка пользователя
    # Используем rowid если id равен None (для SQLite совместимости)
    company_id = comp.get('id') or comp.get('rowid')
    if not company_id:
        logger.error(f"Company ID is None for company: {comp}")
        send_user_friendly_error(update, context, "database_error", "Ошибка базы данных. Обратитесь к администратору.")
        return
    user_checks = get_user_checks(user_id, company_id)
    is_first_upload = len(user_checks) == 0
    
    # Отправляем подсказку для первой загрузки
    if is_first_upload:
        send_first_upload_tip(update, context)
    # save file with meaningful name
    file = context.bot.getFile(doc.file_id)

    # Generate meaningful filename: {bank}_{date}_{time}.pdf
    from datetime import datetime

    now = datetime.now()

    # Temporary name for initial processing
    temp_filename = f"temp_{now.strftime('%Y%m%d_%H%M%S')}.pdf"
    temp_path = str(Path(UPLOADS_DIR) / temp_filename)
    file.download(temp_path)

    # Quick analysis to get bank name for meaningful filename
    try:
        from src.integrations.standard_ai_client import predict_with_standard_ai, check_service_health

        # Try Standard AI first for quick analysis (features заполняются ниже из quick_result)
        if check_service_health():
            ai_result = predict_with_standard_ai({})
            if ai_result['model_used'] == 'standard':
                quick_result = ai_result['prediction']
            else:
                # Fallback to old system for quick analysis
                from src.ml.enhanced_ai_analyzer import EnhancedAIAnalyzer
                analyzer = EnhancedAIAnalyzer()
                quick_result = analyzer.analyze_check(temp_path)
        else:
            # Use old system for quick analysis
            from src.ml.enhanced_ai_analyzer import EnhancedAIAnalyzer
            analyzer = EnhancedAIAnalyzer()
            quick_result = analyzer.analyze_check(temp_path)

        bank_name = quick_result.get(
            "ai_predictions", {}).get(
            "bank", "unknown")
        bank_short = {
            "Сбербанк": "sber",
            "Т-Банк": "tbank",
            "ВТБ": "vtb",
            "Альфа-Банк": "alfa",
            "Альфабанк": "alfa",
            "Райффайзен": "raif",
            "ПСБ": "psb",
        }.get(bank_name, "unknown")
        
        # Извлекаем features из результата
        features = quick_result.get("features", {})

        # Generate final meaningful filename
        final_filename = f"{bank_short}_{now.strftime('%Y%m%d_%H%M%S')}.pdf"
        local_path = str(Path(UPLOADS_DIR) / final_filename)

        # Rename file to meaningful name
        import os

        os.rename(temp_path, local_path)

    except Exception as e:
        # Fallback to original naming if analysis fails
        logger.warning(f"Не удалось определить банк для имени файла: {e}")
        final_filename = f"{doc.file_unique_id}.pdf"
        local_path = str(Path(UPLOADS_DIR) / final_filename)
        os.rename(temp_path, local_path)

    # Отправляем файл на асинхронную обработку
    update.message.reply_text("📄 Файл загружен, начинаю проверку...")
    
    # Логируем начало обработки
    logger.info(f"Starting async PDF processing: {local_path}")
    
    try:
        db_user_id = u.get("id") or u.get("rowid")
        if not db_user_id:
            send_user_friendly_error(
                update,
                context,
                "database_error",
                "Не удалось определить пользователя в системе.",
            )
            return
        task = process_pdf_with_progress.delay(
            file_path=local_path,
            db_user_id=int(db_user_id),
            company_id=int(company_id),
            telegram_chat_id=int(user_id),
        )
        
        # Сохраняем task_id для отслеживания
        context.user_data["processing_task_id"] = task.id
        
        # Отправляем сообщение о начале обработки
        update.message.reply_text(
            "🔄 Обработка запущена в фоновом режиме. "
            "Вы получите уведомление о завершении."
        )
        
        logger.info(f"PDF processing task queued: {task.id}")
        
    except Exception as e:
        logger.error(f"Failed to queue PDF processing task: {e}")
        send_user_friendly_error(update, context, "processing_timeout", str(e))
    # Обработка теперь выполняется асинхронно через Celery
    # Результат будет отправлен пользователю через уведомления


def handle_await_bank(update: Update, context: CallbackContext):
    text = update.message.text.strip()
    if text == "/skip":
        local_path = context.user_data.get("pending_pdf")
        try:
            fields, metadata, features, verdicts = extract_features_and_verdicts(
                local_path)
        except Exception as e:
            update.message.reply_text(f"Ошибка: {e}")
            return ConversationHandler.END
        u, comp = get_user_and_company(update)
        _process_and_store(
            update,
            context,
            local_path,
            fields,
            metadata,
            features,
            verdicts,
            comp)
        context.user_data.pop("pending_pdf", None)
        context.user_data.pop("pending_fields", None)
        return ConversationHandler.END
    else:
        local_path = context.user_data.get("pending_pdf")
        bank_name_raw = text
        # TODO: Implement bank template system
        norm_name = bank_name_raw
        template_path = "templates/"
        update.message.reply_text(
            f"✅ Добавлен банк '{bank_name_raw}'. Шаблон: {template_path}"
        )
        try:
            fields, metadata, features, verdicts = extract_features_and_verdicts(
                local_path)
        except Exception as e:
            update.message.reply_text(f"Ошибка при парсинге: {e}")
            return ConversationHandler.END
        u, comp = get_user_and_company(update)
        _process_and_store(
            update,
            context,
            local_path,
            fields,
            metadata,
            features,
            verdicts,
            comp)
        context.user_data.pop("pending_pdf", None)
        context.user_data.pop("pending_fields", None)
        return ConversationHandler.END


def _process_and_store(
    update, context, local_path, fields, metadata, features, verdicts, comp
):
    """Обработка и сохранение чека"""
    from datetime import datetime

    # Анализ чека с Standard AI системой
    from src.integrations.standard_ai_client import predict_with_standard_ai, check_service_health

    # Check if Standard AI service is available
    use_standard = check_service_health()

    if use_standard:
        # Use Standard AI system
        ai_result = predict_with_standard_ai(features)

        if ai_result['model_used'] == 'fallback':
            logger.warning(
                f"Standard AI failed, used fallback: {
                    ai_result.get('error')}")

        result = ai_result['prediction']
    else:
        # Fallback to old system
        logger.warning("Standard AI service not available, using old system")
        from src.ml.enhanced_ai_analyzer import EnhancedAIAnalyzer
        analyzer = EnhancedAIAnalyzer()
        result = analyzer.analyze_check(local_path)

    # Извлекаем данные из результата анализа
    bank = result.get("ai_predictions", {}).get("bank", "Неизвестно")
    bank_confidence = result.get(
        "ai_predictions", {}).get(
        "bank_confidence", 0.0)
    authenticity = result.get("authenticity", "Неизвестно")
    analysis_verdicts = result.get("verdicts", [])

    # Получаем данные из базового анализа
    basic_analysis = result.get("basic_analysis", {})
    amount = basic_analysis.get("amount", fields.get("amount", "Не указана"))
    date_str = basic_analysis.get("date", fields.get("date_str", "Не указана"))
    time_str = basic_analysis.get("time", fields.get("time_str", "Не указано"))
    status = basic_analysis.get(
        "status", fields.get(
            "status_operation", "Не указан"))

    try:
        file_path = save_file(local_path, comp["pdf_folder_path"])
    except Exception as e:
        file_path = ""
        logger.error("File save failed: %s", e)
    
    # Копируем файл в uploads/ для автоматической обработки
    try:
        import shutil
        from src.utils.paths import get_uploads_path
        
        # Создаем имя файла с префиксом компании для идентификации
        company_prefix = comp.get("name", "Unknown").replace(" ", "_")
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        original_filename = os.path.basename(local_path)
        upload_filename = f"{company_prefix}_{timestamp}_{original_filename}"
        
        upload_path = get_uploads_path(upload_filename)
        shutil.copy2(local_path, str(upload_path))
        logger.info(f"✅ Файл скопирован в uploads/: {upload_filename}")
    except Exception as e:
        logger.warning(f"⚠️ Не удалось скопировать файл в uploads/: {e}")

    # Формируем строку для таблицы
    row = [
        file_path,
        bank,
        status,
        ((date_str or "") + (" " + time_str if time_str else "")) or "",
        authenticity,
        f"{bank_confidence:.3f}",
        "; ".join(analysis_verdicts) if analysis_verdicts else "-",
    ]

    try:
        append_row(comp["csv_file_path"], row)
    except Exception as e:
        logger.error("Append row failed: %s", e)

    user = update.message.from_user
    u = get_user_by_telegram(user.id)

    # Формируем сообщение пользователю
    status_emoji = {
        "Оригинальный": "✅",
        "Подозрительный": "⚠️",
        "Поддельный": "❌",
        "Неизвестно": "❓",
    }

    emoji = status_emoji.get(authenticity, "❓")

    message = f"{emoji} **Результат проверки**\n\n"
    message += f"📄 Файл: {os.path.basename(local_path)}\n"
    message += f"🏦 Банк: {bank}\n"
    message += f"💰 Сумма: {amount}\n"
    message += f"📅 Дата: {date_str}\n"
    message += f"🕐 Время: {time_str}\n"
    message += f"📋 Статус: {status}\n"
    message += f"✨ Подлинность: {authenticity}\n"
    message += f"📊 Уверенность: {int(bank_confidence * 100)}%\n\n"

    # Показываем конкретные проблемы
    if analysis_verdicts:
        message += "⚠️ **Обнаруженные проблемы:**\n"
        for i, verdict in enumerate(analysis_verdicts, 1):
            message += f"{i}. {verdict}\n"
    else:
        message += "✅ Проблем не обнаружено\n"

    # Добавляем информацию о системе AI
    if 'ai_result' in locals() and ai_result.get('model_used') == 'fallback':
        message += "\n⚠️ Использована базовая AI модель (Standard AI недоступна)\n"
    elif 'ai_result' in locals() and ai_result.get('model_used') == 'standard':
        message += "\n🤖 Анализ выполнен Standard AI системой\n"

    # Информация о сохранении
    message += f"\n\n📊 Данные сохранены в CSV: {comp['csv_file_path']}"
    message += f"\n🌐 Просмотр: http://localhost:5050/company-dashboard"

    update.message.reply_text(message, parse_mode="Markdown")
    
    # Отправляем подсказку после анализа
    send_after_upload_tip(update, context)
    
    # Отправляем подсказку по результату
    if authenticity == "Оригинальный":
        send_result_tip(update, context, "authentic")
    elif authenticity == "Подозрительный":
        send_result_tip(update, context, "suspicious")
    else:
        send_result_tip(update, context, "error")
    
    # Проверяем и награждаем достижения
    try:
        user_id = update.effective_user.id
        new_achievements = check_and_award_achievements(user_id)
        if new_achievements:
            from src.gamification.achievements import achievement_system
            for achievement_id in new_achievements:
                achievement = achievement_system.get_achievement_by_id(achievement_id)
                if achievement:
                    send_achievement_notification(update, context, achievement)
    except Exception as e:
        logger.error(f"Error checking achievements: {e}")

    # AI Learning System Integration
    try:
        # Сохранение в БД
        # Используем rowid если id равен None (для SQLite совместимости)
        company_id = comp.get('id') or comp.get('rowid')
        check_id = save_check(
            company_id=company_id,
            user_id=u["id"],
            filename=os.path.basename(local_path),
            file_path=file_path,
            issuer_bank=bank,
            status_operation=status,
            date_str=date_str,
            time_str=time_str,
            authenticity=authenticity,
            probability=bank_confidence,
            verdicts=analysis_verdicts,  # Список проблем
            metadata=metadata,
            features=features,
            operation_dt=fields.get("operation_dt"),
        )

        # Log prediction for tracking
        if check_id:
            log_prediction(
                check_id=check_id,
                model_type="enhanced_ai_analyzer",
                predicted_bank=bank,
                predicted_amount=amount,
                predicted_status=status,
                confidence=bank_confidence,
            )

        # Check if adaptive retraining is needed
        retrain_result = check_and_retrain()
        if retrain_result["status"] == "retraining_completed":
            logger.info(
                f"Adaptive retraining completed: {
                    retrain_result['message']}")

        # Check if admin should be notified about uncertain checks
        should_notify, uncertain_count = should_notify_admin()
        if should_notify:
            # Send notification to super-admin
            notify_admin_uncertain_checks(uncertain_count)

        # Notify company admin about new check
        check_data = {
            "filename": os.path.basename(local_path),
            "issuer_bank": fields.get("issuer_bank"),
            "date_str": fields.get("date_str"),
            "authenticity": authenticity,
            "amount": fields.get("amount"),
        }
        # Используем rowid если id равен None (для SQLite совместимости)
        company_id = comp.get('id') or comp.get('rowid')
        notify_company_admin(company_id, check_data, context)

    except Exception as e:
        logger.error(f"Error in AI learning integration: {e}")


def label_command(update: Update, context: CallbackContext):
    args = context.args
    if len(args) < 2:
        update.message.reply_text(
            "Использование: /label <check_id> <статус>\nСтатусы: Оригинальный, Подозрительный, Поддельный, Неизвестно"
        )
        return
    try:
        check_id = int(args[0])
        status = args[1]

        # Маппинг статусов
        status_mapping = {
            "Оригинальный": "Оригинальный",
            "Подозрительный": "Подозрительный",
            "Поддельный": "Поддельный",
            "Неизвестно": "Неизвестно",
            # Обратная совместимость
            "Original": "Оригинальный",
            "Suspicious": "Подозрительный",
            "Fake": "Поддельный",
            "Unknown": "Неизвестно",
            # Числовые метки для обратной совместимости
            "1": "Оригинальный",
            "0": "Подозрительный",
        }

        if status not in status_mapping:
            update.message.reply_text(
                "Неверный статус. Используйте: Оригинальный, Подозрительный, Поддельный, Неизвестно"
            )
            return

        russian_status = status_mapping[status]
        set_check_label(check_id, russian_status)
        update.message.reply_text(f"✅ Статус установлен: {russian_status}")
    except Exception as e:
        update.message.reply_text(f"Ошибка: {e}")


def retrain_command(update: Update, context: CallbackContext):
    update.message.reply_text("Запускаю переобучение модели...")
    rows = get_all_labeled()
    if not rows or len(rows) < 5:
        update.message.reply_text(
            "Недостаточно размеченных примеров (нужно минимум 5)."
        )
        return
    X = []
    y = []
    for r in rows:
        fid, fjson, label = r
        try:
            features = json.loads(fjson)
            X.append(features)
            y.append(label)
        except BaseException:
            continue
    from src.ml.ml_model import train_model

    try:
        train_model(X, y, epochs=200, batch_size=16)
        update.message.reply_text("Модель переобучена и сохранена.")
    except Exception as e:
        update.message.reply_text(f"Ошибка при обучении: {e}")


def my_sheet(update: Update, context: CallbackContext):
    u, comp = get_user_and_company(update)
    if not u or not comp:
        update.message.reply_text("Вы не зарегистрированы.")
        return
    update.message.reply_text(
        f"CSV файл компании: {comp['csv_file_path']}\n🌐 Веб-интерфейс: http://localhost:5050/company-dashboard"
    )


def help_cmd(update: Update, context: CallbackContext):
    user = get_user_by_telegram(update.effective_user.id)
    if user:
        company = get_company_by_id(user["company_id"])
        is_admin = user.get("is_company_admin", 0)
        is_super_admin = is_super_admin(update.effective_user.id)

        help_text = f"""❓ **PDF Check Auth Bot - Помощь**

👤 **Пользователь:** {user['first_name']} {user['last_name']}
🏢 **Компания:** {company['name']}
{'👑 **Роль:** Администратор компании' if is_admin else '👤 **Роль:** Пользователь'}

**Выберите интересующий раздел:**"""

        if is_admin:
            help_text += """

🔔 **Настройки уведомлений:**
• /notifications — управление уведомлениями"""

        help_text += """

⚙️ **Административные:**
• /label <id> <0|1> — проставить метку
• /retrain — переобучить модель"""

        if is_super_admin:
            help_text += """

🔧 **Суперадминистратор:**
• /admin_stats — статистика системы
• /admin_users — список пользователей
• /admin_companies — список компаний
• /admin_checks — статистика чеков
• /admin_ml_status — статус ML модели
• /admin_system_health — здоровье системы
• /admin_restart_ml — перезапуск ML системы
• /review_needed — показать чеки, требующие проверки"""

        help_text += f"""

🌐 **Веб-интерфейс:**
• http://localhost:5050/company-dashboard

❓ **Помощь:**
• /help — показать это сообщение"""
    else:
        help_text = """🤖 **PDF Check Auth Bot**

📝 **Регистрация:**
• /register — регистрация в системе

❓ **Помощь:**
• /help — показать это сообщение"""

    update.message.reply_text(
        help_text, 
        parse_mode="Markdown",
        reply_markup=create_help_keyboard()
    )


def is_super_admin(user_id):
    """Проверяет, является ли пользователь суперадминистратором"""
    return user_id == SUPER_ADMIN_TELEGRAM_ID


def admin_stats(update: Update, context: CallbackContext):
    """Показывает статистику системы"""
    if not is_super_admin(update.effective_user.id):
        update.message.reply_text(
            "❌ Доступ запрещен. Только для суперадминистраторов."
        )
        return

    try:
        import requests

        response = requests.get(
            "http://localhost:5050/api/stats",
            auth=(
                "admin",
                "admin123"),
            timeout=10)
        if response.status_code == 200:
            stats = response.json()
            stats_text = f"""📊 **СТАТИСТИКА СИСТЕМЫ**

👥 **Пользователи:** {stats.get('total_users', 0)}
🏢 **Компании:** {stats.get('total_companies', 0)}
📄 **Чеки:** {stats.get('total_checks', 0)}
✅ **Оригинальные:** {stats.get('originals', 0)}
⚠️ **Подозрительные:** {stats.get('suspicious', 0)}

🤖 **ML Модель:**
• Точность: {stats.get('model_accuracy', 'Не обуче на')}
• Время обучения: {stats.get('training_time', 'Не обучена')}

🌐 **Веб-интерфейс:** http://localhost:5050"""
            update.message.reply_text(stats_text)
        else:
            update.message.reply_text("❌ Ошибка получения статистики")
    except Exception as e:
        update.message.reply_text(f"❌ Ошибка: {e}")


def admin_users(update: Update, context: CallbackContext):
    """Показывает список пользователей"""
    if not is_super_admin(update.effective_user.id):
        update.message.reply_text(
            "❌ Доступ запрещен. Только для суперадминистраторов."
        )
        return

    try:
        from src.db import get_conn

        conn = get_conn()
        cur = conn.cursor()
        cur.execute(
            """
            SELECT u.first_name, u.last_name, u.telegram_id, c.name as company_name,
                   COUNT(ch.id) as checks_count
            FROM users u
            LEFT JOIN companies c ON u.company_id = c.id
            LEFT JOIN checks ch ON u.id = ch.user_id
            GROUP BY u.id
            ORDER BY checks_count DESC
        """
        )
        users = cur.fetchall()
        conn.close()

        if users:
            users_text = "👥 **СПИСОК ПОЛЬЗОВАТЕЛЕЙ:**\n\n"
            for user in users[:10]:  # Показываем первых 10
                users_text += f"• {user[0]} {user[1]} (ID: {user[2]})\n"
                users_text += f"  🏢 {user[3] or 'Без компании'}\n"
                users_text += f"  📄 Чеков: {user[4]}\n\n"

            if len(users) > 10:
                users_text += f"... и еще {len(users) - 10} пользователей"
        else:
            users_text = "👥 Пользователи не найдены"

        update.message.reply_text(users_text)
    except Exception as e:
        update.message.reply_text(f"❌ Ошибка: {e}")


def admin_companies(update: Update, context: CallbackContext):
    """Показывает список компаний"""
    if not is_super_admin(update.effective_user.id):
        update.message.reply_text(
            "❌ Доступ запрещен. Только для суперадминистраторов."
        )
        return

    try:
        from src.db import get_conn

        conn = get_conn()
        cur = conn.cursor()
        cur.execute(
            """
            SELECT c.name, c.created_at,
                   COUNT(u.id) as users_count,
                   COUNT(ch.id) as checks_count
            FROM companies c
            LEFT JOIN users u ON c.id = u.company_id
            LEFT JOIN checks ch ON c.id = ch.company_id
            GROUP BY c.id
            ORDER BY checks_count DESC
        """
        )
        companies = cur.fetchall()
        conn.close()

        if companies:
            companies_text = "🏢 **СПИСОК КОМПАНИЙ:**\n\n"
            for company in companies:
                companies_text += f"• **{company[0]}**\n"
                companies_text += (
                    f"  📅 Создана: {company[1][:10] if company[1] else 'Неизвестно'}\n"
                )
                companies_text += f"  👥 Пользователей: {company[2]}\n"
                companies_text += f"  📄 Чеков: {company[3]}\n\n"
        else:
            companies_text = "🏢 Компании не найдены"

        update.message.reply_text(companies_text)
    except Exception as e:
        update.message.reply_text(f"❌ Ошибка: {e}")


def admin_checks(update: Update, context: CallbackContext):
    """Показывает статистику чеков"""
    if not is_super_admin(update.effective_user.id):
        update.message.reply_text(
            "❌ Доступ запрещен. Только для суперадминистраторов."
        )
        return

    try:
        from src.db import get_conn

        conn = get_conn()
        cur = conn.cursor()

        # Общая статистика
        cur.execute("SELECT COUNT(*) FROM checks")
        total_checks = cur.fetchone()[0]

        cur.execute(
            "SELECT COUNT(*) FROM checks WHERE label IN ('Original', 'Оригинальный')"
        )
        original_checks = cur.fetchone()[0]

        cur.execute(
            "SELECT COUNT(*) FROM checks WHERE label IN ('Suspicious', 'Подозрительный')"
        )
        suspicious_checks = cur.fetchone()[0]

        # Статистика по банкам
        cur.execute(
            """
            SELECT issuer_bank, COUNT(*) as count
            FROM checks
            WHERE issuer_bank IS NOT NULL
            GROUP BY issuer_bank
            ORDER BY count DESC
            LIMIT 5
        """
        )
        bank_stats = cur.fetchall()

        conn.close()

        checks_text = f"""📄 **СТАТИСТИКА ЧЕКОВ**

📊 **Общая статистика:**
• Всего чеков: {total_checks}
• Оригинальные: {original_checks}
• Подозрительные: {suspicious_checks}

🏦 **Топ-5 банков:**
"""
        for bank, count in bank_stats:
            checks_text += f"• {bank}: {count} чеков\n"

        update.message.reply_text(checks_text)
    except Exception as e:
        update.message.reply_text(f"❌ Ошибка: {e}")


def admin_ml_status(update: Update, context: CallbackContext):
    """Показывает статус ML модели"""
    if not is_super_admin(update.effective_user.id):
        update.message.reply_text(
            "❌ Доступ запрещен. Только для суперадминистраторов."
        )
        return

    try:
        import requests

        response = requests.get(
            "http://localhost:5050/api/ml/status",
            auth=("admin", "admin123"),
            timeout=10,
        )
        if response.status_code == 200:
            ml_status = response.json()
            models = ml_status.get("models", {})
            auth_model = models.get("auth", {})
            multitask_model = models.get("multitask", {})

            auth_status = (
                "✅ Загружена" if auth_model.get(
                    "loaded", False) else "❌ Не загружена")
            multitask_status = (
                "✅ Загружена"
                if multitask_model.get("loaded", False)
                else "❌ Не загружена"
            )

            status_text = f"""🤖 **СТАТУС ML МОДЕЛИ**

📊 **Модель аутентичности:**
• Статус: {auth_status}
• Версия: {auth_model.get('version', 'Неизве стно')}
• Тип: {auth_model.get('type', 'Неи звестно')}

📊 **Мультизадачная модель:**
• Статус: {multitask_status}
• Версия: {multitask_model.get('version', 'Неизве стно')}
• Тип: {multitask_model.get('type', 'Неи звестно')}

📈 **Данные для обучения:**
• Размеченных чеков: {ml_status.get('training_data', {}).get('labeled', 0)}/{ml_status.get('training_data', {}).get('total', 0)}
• Процент размеченных: {ml_status.get('training_data', {}).get('percentage ', 0):.1f}%

🔧 **Доступные модели:** {', '.join(ml_status.get('available_models', []))}"""
            update.message.reply_text(status_text)
        else:
            update.message.reply_text("❌ Ошибка получения статуса ML")
    except Exception as e:
        update.message.reply_text(f"❌ Ошибка: {e}")


def admin_system_health(update: Update, context: CallbackContext):
    """Показывает здоровье системы"""
    if not is_super_admin(update.effective_user.id):
        update.message.reply_text(
            "❌ Доступ запрещен. Только для суперадминистраторов."
        )
        return

    try:
        import requests

        response = requests.get(
            "http://localhost:5050/api/health",
            auth=(
                "admin",
                "admin123"),
            timeout=10)
        if response.status_code == 200:
            health = response.json()
            health_text = f"""🏥 **ЗДОРОВЬЕ СИСТЕМЫ**

✅ **Статус:** {health.get('status', 'Неизве стно')}
🕐 **Время работы:** {health.get('uptime', 'Неизвестно') }
💾 **Память:** {health.get('memory_usage', 'Неизвес тно')}
📊 **База данных:** {health.get('database_status', 'Неизвестно')}
🤖 **ML система:** {health.get('ml_status', 'Неизвест но')}
🌐 **Веб-сервер:** {health.get('web_status', 'Неизвестно ')}"""
            update.message.reply_text(health_text)
        else:
            update.message.reply_text("❌ Ошибка получения статуса системы")
    except Exception as e:
        update.message.reply_text(f"❌ Ошибка: {e}")


def admin_restart_ml(update: Update, context: CallbackContext):
    """Перезапускает ML систему"""
    if not is_super_admin(update.effective_user.id):
        update.message.reply_text(
            "❌ Доступ запрещен. Только для суперадминистраторов."
        )
        return

    try:
        import requests

        response = requests.post(
            "http://localhost:5050/api/train/start",
            auth=("admin", "admin123"),
            timeout=30,
        )
        if response.status_code == 200:
            update.message.reply_text(
                "🔄 ML система перезапущена. Обучение началось.")
        else:
            update.message.reply_text("❌ Ошибка перезапуска ML системы")
    except Exception as e:
        update.message.reply_text(f"❌ Ошибка: {e}")


def notify_admin_uncertain_checks(count):
    """Отправляет уведомление суперадминистратору о неопределенных чеках"""
    try:
        from telegram import Bot

        from src.config import TELEGRAM_TOKEN

        # ID суперадминистратора
        super_admin_id = SUPER_ADMIN_TELEGRAM_ID

        bot = Bot(token=TELEGRAM_TOKEN)

        # Получаем примеры неопределенных чеков
        uncertain_checks = get_uncertain_checks(limit=5)

        message = f"🚨 **ТРЕБУЕТСЯ ПРОВЕРКА**\n\n"
        message += f"Найдено {
            count} неопределенных чеков (уверенность < 70%)\n\n"

        if uncertain_checks:
            message += "**Примеры чеков для проверки:**\n"
            for i, check in enumerate(uncertain_checks[:3], 1):
                confidence_pct = check.get("confidence", 0) * 100
                message += f"{i}. ID {check.get('check_id', 'N/A')} - {
                    check.get('filename', 'Unknown')} "
                message += f"(уверенность: {confidence_pct:.1f}%)\n"

        message += f"\n🔗 Веб-интерфейс: http://localhost:5050"
        message += f"\n📋 Команда: /review_needed"

        bot.send_message(
            chat_id=super_admin_id,
            text=message,
            parse_mode="Markdown")
        logger.info(
            f"Sent uncertain checks notification to super-admin: {count} checks")

    except Exception as e:
        logger.error(f"Error sending uncertain checks notification: {e}")


def review_needed_command(update: Update, context: CallbackContext):
    """Показывает количество чеков, требующих проверки"""
    if not is_super_admin(update.effective_user.id):
        update.message.reply_text(
            "❌ Доступ запрещен. Только для суперадминистраторов."
        )
        return

    try:
        should_notify, count = should_notify_admin()

        if count > 0:
            message = f"🔍 **ОЧЕРЕДЬ ПРОВЕРКИ**\n\n"
            message += f"Неопределенных чеков: **{count}**\n"
            message += f"Порог уведомления: {ADMIN_NOTIFICATION_THRESHOLD}\n\n"

            # Получаем примеры
            uncertain_checks = get_uncertain_checks(limit=5)
            if uncertain_checks:
                message += "**Последние неопределенные чеки:**\n"
                for i, check in enumerate(uncertain_checks[:3], 1):
                    confidence_pct = check.get("confidence", 0) * 100
                    message += f"{i}. ID {check.get('check_id', 'N/A')} - {
                        check.get('filename', 'Unknown')} "
                    message += f"({confidence_pct:.1f}%)\n"

            message += f"\n🔗 Веб-интерфейс: http://localhost:5050"
        else:
            message = "✅ **ВСЕ ЧЕКИ ПРОВЕРЕНЫ**\n\nНет неопределенных чеков, требующих проверки."

        update.message.reply_text(message, parse_mode="Markdown")

    except Exception as e:
        logger.error(f"Error in review_needed command: {e}")
        update.message.reply_text(f"❌ Ошибка: {e}")


def my_checks_command(update: Update, context: CallbackContext):
    """Показать чеки компании пользователя"""
    user = get_user_by_telegram(update.effective_user.id)
    if not user:
        update.message.reply_text(
            "❌ Вы не зарегистрированы. Используйте /register для регистрации."
        )
        return

    company = get_company_by_id(user["company_id"])
    checks = get_user_checks_compat(update.effective_user.id, limit=10)

    if not checks:
        update.message.reply_text(
            f"📊 У вас пока нет документов в компании «{company['name']}». "
            "Загрузите PDF здесь или в веб-интерфейсе под тем же аккаунтом."
        )
        return

    response = f"📊 **Ваши документы** ({company['name']})\n\n"
    for check in checks:
        status_icon = (
            "✅" if check["authenticity"] in [
                "Original",
                "Оригинальный"] else (
                "⚠️" if check["authenticity"] in [
                    "Suspicious",
                    "Подозрительный"] else "❌" if check["authenticity"] in [
                    "Fake",
                    "Поддельный"] else "❓"))
        response += f"{status_icon} **{check['filename']}**\n"
        response += f"   🏦 Банк: {check['issuer_bank'] or 'Неизвестно'}\n"
        response += f"   📅 Дата: {check['date_str'] or 'Не указана'}\n"

        # Извлекаем сумму из features_json
        amount = "Не указана"
        if check.get("features_json"):
            try:
                features = json.loads(check["features_json"])
                amount = features.get("amount", "Не указана")
            except BaseException:
                pass

        response += f"   💰 Сумма: {amount}\n"
        response += f"   🎯 Вердикт: {check['authenticity']}\n\n"

    response += f"📈 Всего чеков: {len(checks)}\n"
    response += "💡 Используйте /my_checks_all для полного списка"

    update.message.reply_text(response, parse_mode="Markdown")


def my_stats_command(update: Update, context: CallbackContext):
    """Показать статистику компании с рейтингами и таблицей лидеров"""
    user = get_user_by_telegram(update.effective_user.id)
    if not user:
        update.message.reply_text(
            "❌ Вы не зарегистрированы. Используйте /register для регистрации."
        )
        return

    company = get_company_by_id(user["company_id"])
    stats = get_company_statistics(user["company_id"])

    response = f"📊 **Статистика компании: {company['name']}**\n\n"
    response += f"📄 Всего чеков: {stats['total']}\n"
    response += f"✅ Подлинные: {stats['originals']}\n"
    response += f"⚠️ Подозрительные: {stats['suspicious']}\n"
    response += f"❓ Без метки: {stats['unlabeled']}\n\n"

    if stats["banks"]:
        response += "🏦 **По банкам:**\n"
        for bank, count in stats["banks"].items():
            response += f"   {bank}: {count}\n"

    response += f"\n📅 Последний чек: {
        stats['last_check_date'] or 'Нет данных'}"

    keyboard = [
        [InlineKeyboardButton("🏠 Главное меню", callback_data="nav_main")]
    ]

    update.message.reply_text(
        response,
        parse_mode="Markdown",
        reply_markup=InlineKeyboardMarkup(keyboard)
    )


def my_dashboard_command(update: Update, context: CallbackContext):
    """Сводка по компании и те же кнопки, что в упрощённом дашборде (команда /my_dashboard)."""
    from src.bot import callback_messages
    from src.bot.ui.keyboards import create_dashboard_keyboard

    user = get_user_by_telegram(update.effective_user.id)
    if not user:
        update.message.reply_text(
            "❌ Вы не зарегистрированы. Используйте /register для регистрации."
        )
        return

    text, _ = callback_messages.my_stats_message(update.effective_user.id)
    stats = get_company_statistics(user["company_id"])
    nav_user = {
        "is_admin": user.get("role") == "admin" or bool(user.get("is_company_admin")),
        "is_super_admin": False,
    }
    nav_company = {
        "suspicious_count": stats.get("suspicious", 0),
        "checks_count": stats.get("total", 0),
    }
    keyboard = create_dashboard_keyboard(nav_user, nav_company)

    update.message.reply_text(
        text,
        parse_mode="Markdown",
        reply_markup=keyboard,
    )


def achievements_command(update: Update, context: CallbackContext):
    """Команда /achievements - просмотр достижений пользователя"""
    user_id = update.effective_user.id
    
    try:
        # Получаем данные пользователя
        user_data = get_user_by_telegram(user_id)
        if not user_data:
            update.message.reply_text(
                "❌ Пользователь не найден. Пожалуйста, зарегистрируйтесь командой /register",
                reply_markup=create_main_menu_keyboard()
            )
            return
        
        # Получаем достижения пользователя
        user_achievements = get_user_achievements(user_id)
        user_stats = calculate_user_stats(user_id)
        
        # Формируем сообщение
        message = "🏆 **Ваши достижения**\n\n"
        
        if not user_achievements:
            message += "У вас пока нет достижений. Продолжайте использовать бота для их получения!\n\n"
            message += "**Доступные достижения:**\n"
            
            # Показываем все доступные достижения
            from src.gamification.achievements import achievement_system
            for achievement_id, achievement in achievement_system.achievements.items():
                progress = get_achievement_progress(user_id, achievement_id, user_stats)
                if progress < 1.0:
                    message += f"🔒 {achievement.icon} **{achievement.title}**\n"
                    message += f"   {achievement.description}\n"
                    if progress > 0:
                        message += f"   Прогресс: {int(progress * 100)}%\n"
                    message += "\n"
        else:
            # Показываем полученные достижения
            message += "**Полученные достижения:**\n"
            for achievement in user_achievements:
                message += f"✅ {achievement['icon']} **{achievement['title']}**\n"
                message += f"   {achievement['description']}\n"
                message += f"   Получено: {achievement['earned_at']}\n\n"
            
            # Показываем прогресс по остальным достижениям
            message += "**Доступные достижения:**\n"
            from src.gamification.achievements import achievement_system
            earned_ids = {a['achievement_id'] for a in user_achievements}
            
            for achievement_id, achievement in achievement_system.achievements.items():
                if achievement_id not in earned_ids:
                    progress = get_achievement_progress(user_id, achievement_id, user_stats)
                    message += f"🔒 {achievement.icon} **{achievement.title}**\n"
                    message += f"   {achievement.description}\n"
                    if progress > 0:
                        message += f"   Прогресс: {int(progress * 100)}%\n"
                    message += "\n"
        
        # Добавляем общую статистику
        message += f"**📊 Общая статистика:**\n"
        message += f"• Всего чеков: {user_stats.get('total_checks', 0)}\n"
        message += f"• Подлинных чеков: {user_stats.get('authentic_checks', 0)}\n"
        message += f"• Компаний: {user_stats.get('companies_count', 0)}\n"
        message += f"• Дней использования: {user_stats.get('days_active', 0)}\n"
        
        update.message.reply_text(
            message,
            parse_mode="Markdown",
            reply_markup=create_main_menu_keyboard()
        )
        
    except Exception as e:
        logger.error(f"Error in achievements_command: {e}")
        update.message.reply_text(
            "❌ Ошибка при получении достижений. Попробуйте позже.",
            reply_markup=create_main_menu_keyboard()
        )


def my_rating_command(update: Update, context: CallbackContext):
    """Показать рейтинг пользователя"""
    user = get_user_by_telegram(update.effective_user.id)
    if not user:
        update.message.reply_text(
            "❌ Вы не зарегистрированы. Используйте /register для регистрации."
        )
        return

    try:
        # Получаем статистику пользователя
        user_stats = get_company_checks(user["company_id"], limit=1000)
        
        # Создаем метрики для расчета рейтинга
        metrics = RatingMetrics(
            total_checks=len(user_stats),
            authentic_checks=sum(1 for check in user_stats if check.get('authenticity') == 'Оригинальный'),
            suspicious_checks=sum(1 for check in user_stats if check.get('authenticity') == 'Подозрительный'),
            total_amount=0.0,  # TODO: Calculate from check data
            average_amount=0.0,  # TODO: Calculate from check data
            activity_streak=0,  # TODO: Calculate activity streak
            days_active=0,  # TODO: Calculate days active
            quality_score=0.0,  # TODO: Calculate quality score
            consistency_score=0.0,  # TODO: Calculate consistency score
            efficiency_score=0.0,  # TODO: Calculate efficiency score
            achievements_count=0,  # TODO: Get from achievements system
            company_contributions=0  # TODO: Calculate company contributions
        )
        
        # Рассчитываем рейтинг
        rating = calculate_user_rating(user["id"], metrics)
        
        if rating:
            rating.username = user.get("first_name", "Пользователь")
            message = format_rating_message(rating)
        else:
            message = "❌ Не удалось рассчитать рейтинг."
        
        # Создаем клавиатуру с дополнительными опциями
        keyboard = [
            [
                InlineKeyboardButton("📊 Детальная статистика", callback_data="stats_detailed"),
                InlineKeyboardButton("🏆 Таблица лидеров", callback_data="stats_leaderboard")
            ],
            [
                InlineKeyboardButton("📈 Тренды", callback_data="stats_trends"),
                InlineKeyboardButton("📊 Сравнение", callback_data="stats_comparison")
            ],
            [
                InlineKeyboardButton("🔙 Назад", callback_data="nav_back")
            ]
        ]
        
        update.message.reply_text(
            message,
            parse_mode="Markdown",
            reply_markup=InlineKeyboardMarkup(keyboard)
        )
        
    except Exception as e:
        logger.error(f"Error in my_rating_command: {e}")
        update.message.reply_text(
            "❌ Ошибка при получении рейтинга. Попробуйте позже."
        )


def leaderboard_command(update: Update, context: CallbackContext):
    """Показать таблицу лидеров"""
    try:
        # Получаем таблицу лидеров пользователей
        user_leaderboard = get_user_leaderboard(limit=10)
        
        message = "🏆 **Таблица лидеров пользователей**\n\n"
        
        if user_leaderboard:
            for i, rating in enumerate(user_leaderboard):
                rank_emoji = "🥇" if i == 0 else "🥈" if i == 1 else "🥉" if i == 2 else f"{i + 1}."
                message += f"{rank_emoji} **{rating.username}** - {rating.total_rating:.1f}/100\n"
                message += f"   📊 Качество: {rating.quality_rating:.1f} | 🚀 Активность: {rating.activity_rating:.1f}\n\n"
        else:
            message += "Пока нет данных для таблицы лидеров."
        
        # Создаем клавиатуру с дополнительными опциями
        keyboard = [
            [
                InlineKeyboardButton("🏢 Лидеры компаний", callback_data="leaderboard_companies"),
                InlineKeyboardButton("📊 Моя статистика", callback_data="stats_personal")
            ],
            [
                InlineKeyboardButton("🔙 Назад", callback_data="nav_back")
            ]
        ]
        
        update.message.reply_text(
            message,
            parse_mode="Markdown",
            reply_markup=InlineKeyboardMarkup(keyboard)
        )
        
    except Exception as e:
        logger.error(f"Error in leaderboard_command: {e}")
        update.message.reply_text(
            "❌ Ошибка при получении таблицы лидеров. Попробуйте позже."
        )


def faq_command(update: Update, context: CallbackContext):
    """Команда /faq - часто задаваемые вопросы"""
    try:
        message = "❓ **Часто задаваемые вопросы**\n\n"
        message += "Выберите категорию, которая вас интересует:"
        
        keyboard = create_faq_keyboard()
        
        update.message.reply_text(
            message,
            parse_mode="Markdown",
            reply_markup=keyboard
        )
        
    except Exception as e:
        logger.error(f"Error in faq_command: {e}")
        update.message.reply_text(
            "❌ Ошибка при загрузке FAQ. Попробуйте позже.",
            reply_markup=create_main_menu_keyboard()
        )


def notifications_settings_command(update: Update, context: CallbackContext):
    """Управление настройками уведомлений"""
    user = get_user_by_telegram(update.effective_user.id)
    if not user:
        update.message.reply_text(
            "❌ Вы не зарегистрированы. Используйте /register для регистрации."
        )
        return

    company = get_company_by_id(user["company_id"])
    is_admin = user.get("is_company_admin", 0)

    if not is_admin:
        update.message.reply_text(
            "❌ Только администраторы компании могут управлять уведомлениями."
        )
        return

    notifications_enabled = user.get("notifications_enabled", 1)
    status_text = "включены" if notifications_enabled else "выключены"
    status_icon = "🔔" if notifications_enabled else "🔕"

    response = f"{status_icon} **Настройки уведомлений**\n\n"
    response += f"Компания: {company['name']}\n"
    response += f"Статус: {status_text}\n\n"
    response += "Выберите действие:"

    keyboard = []
    if notifications_enabled:
        keyboard.append(
            [
                InlineKeyboardButton(
                    "🔕 Выключить уведомления", callback_data="notif_disable"
                )
            ]
        )
    else:
        keyboard.append(
            [
                InlineKeyboardButton(
                    "🔔 Включить уведомления", callback_data="notif_enable"
                )
            ]
        )

    keyboard.append([InlineKeyboardButton(
        "🔙 Назад к дашборду", callback_data="cmd_my_dashboard")])

    update.message.reply_text(
        response,
        parse_mode="Markdown",
        reply_markup=InlineKeyboardMarkup(keyboard))


def callback_query_handler(update: Update, context: CallbackContext):
    """Обработчик callback'ов от inline клавиатур"""
    query = update.callback_query
    query.answer()

    data = query.data

    if data == "cmd_my_checks":
        my_checks_command(update, context)
    elif data == "cmd_my_stats":
        my_stats_command(update, context)
    elif data == "cmd_my_dashboard":
        my_dashboard_command(update, context)
    elif data == "cmd_notifications":
        notifications_settings_command(update, context)
    elif data == "notif_enable":
        update_notification_settings(update.effective_user.id, True)
        query.edit_message_text("🔔 Уведомления включены!")
    elif data == "notif_disable":
        update_notification_settings(update.effective_user.id, False)
        query.edit_message_text("🔕 Уведомления выключены!")


def notify_company_admin(company_id, check_data, context):
    """Уведомить администратора компании о новом чеке"""
    try:
        admin = get_company_admin(company_id)
        if not admin or not admin.get("notifications_enabled", 1):
            return

        company = get_company_by_id(company_id)

        message = f"📄 **Новый чек в компании {company['name']}**\n\n"
        message += f"📁 Файл: {check_data['filename']}\n"
        message += f"🏦 Банк: {check_data['issuer_bank'] or 'Неизвестно'}\n"
        message += f"📅 Дата: {check_data['date_str'] or 'Не указана'}\n"
        message += f"🎯 Вердикт: {check_data['authenticity']}\n"
        message += f"💰 Сумма: {check_data.get('amount', 'Не указана')}\n\n"
        message += "💡 Используйте /my_checks для просмотра всех чеков\n"
        message += "🌐 Веб-интерфейс: http://localhost:5050/company-dashboard"

        import asyncio

        asyncio.run(
            context.bot.send_message(
                chat_id=admin["telegram_id"],
                text=message,
                parse_mode="Markdown",
            )
        )
        logger.info(f"Sent notification to company admin {
            admin['telegram_id']} about new check")

    except Exception as e:
        logger.error(f"Error sending notification to company admin: {e}")


def main():
    if not TELEGRAM_TOKEN:
        print("TELEGRAM_TOKEN не задан (в config.py).")
        return
    from src.bot.ptb_sync_compat import install_ptb_v20_sync_compatibility

    install_ptb_v20_sync_compatibility()

    # Ensure uploads directory exists and DB initialized when starting the bot
    try:
        os.makedirs(UPLOADS_DIR, exist_ok=True)
    except Exception as e:
        logger.warning(f"Failed to create uploads dir {UPLOADS_DIR}: {e}")

    try:
        init_db()
    except Exception as e:
        logger.warning(f"Failed to initialize DB in bot main(): {e}")
    
    # Инициализация persistence для FSM состояний
    try:
        from src.bot.fsm_persistence import fsm_state_manager
        persistence = PicklePersistence(filepath="bot_persistence.pkl")
        logger.info("FSM persistence initialized")
    except Exception as e:
        logger.warning(f"Failed to initialize FSM persistence: {e}")
        persistence = None
    
    app_builder = Application.builder().token(TELEGRAM_TOKEN)
    if persistence is not None:
        app_builder = app_builder.persistence(persistence)
    application = app_builder.build()

    conv = ConversationHandler(
        entry_points=[CommandHandler("register", register_start)],
        states={
            ASK_FIRST: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, register_first)
            ],
            ASK_LAST: [MessageHandler(filters.TEXT & ~filters.COMMAND, register_last)],
            ASK_COMPANY: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, register_company)
            ],
            ASK_PASSWORD_NEW: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, register_password_new)
            ],
            ASK_PASSWORD_EXIST: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, register_password_exist)
            ],
            AWAIT_BANK: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, handle_await_bank)
            ],
        },
        fallbacks=[CommandHandler("cancel", cancel_register)],
    )

    change_company_conv = ConversationHandler(
        entry_points=[CommandHandler("change_company", change_company_start)],
        states={
            ASK_NEW_COMPANY: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, change_company_name)
            ],
            ASK_NEW_PASSWORD: [
                MessageHandler(filters.TEXT & ~filters.COMMAND, change_company_password)
            ],
        },
        fallbacks=[CommandHandler("cancel", cancel_change_company)],
    )

    create_company_conv = ConversationHandler(
        entry_points=[
            CommandHandler(
                "create_company",
                create_company_start)],
        states={
            ASK_NEW_COMPANY_NAME: [
                MessageHandler(
                    filters.TEXT & ~filters.COMMAND,
                    create_company_name)],
            ASK_NEW_COMPANY_PASSWORD: [
                MessageHandler(
                    filters.TEXT & ~filters.COMMAND,
                    create_company_password)],
        },
        fallbacks=[
            CommandHandler(
                "cancel",
                cancel_create_company)],
    )

    application.add_handler(CommandHandler("start", start))
    application.add_handler(conv)
    application.add_handler(change_company_conv)
    application.add_handler(create_company_conv)
    application.add_handler(MessageHandler(filters.Document.ALL, handle_document))
    application.add_handler(CommandHandler("label", label_command))
    application.add_handler(CommandHandler("retrain", retrain_command))
    application.add_handler(CommandHandler("my_sheet", my_sheet))
    application.add_handler(CommandHandler("help", help_cmd))

    # Добавляем обработчик callback-запросов от inline-кнопок
    application.add_handler(CallbackQueryHandler(handle_callback_query))

    # Company commands
    application.add_handler(CommandHandler("my_checks", my_checks_command))
    application.add_handler(CommandHandler("my_stats", my_stats_command))
    application.add_handler(CommandHandler("my_dashboard", my_dashboard_command))
    application.add_handler(CommandHandler("achievements", achievements_command))
    application.add_handler(CommandHandler("faq", faq_command))
    application.add_handler(CommandHandler("my_rating", my_rating_command))
    application.add_handler(CommandHandler("leaderboard", leaderboard_command))
    application.add_handler(
        CommandHandler(
            "notifications",
            notifications_settings_command))
    # notif_* и cmd_* из inline-клавиатур обрабатываются в handle_callback_query

    # Административные команды
    application.add_handler(CommandHandler("admin_stats", admin_stats))
    application.add_handler(CommandHandler("admin_users", admin_users))
    application.add_handler(CommandHandler("admin_companies", admin_companies))
    application.add_handler(CommandHandler("admin_checks", admin_checks))
    application.add_handler(CommandHandler("admin_ml_status", admin_ml_status))
    application.add_handler(CommandHandler("admin_system_health", admin_system_health))
    application.add_handler(CommandHandler("admin_restart_ml", admin_restart_ml))
    application.add_handler(CommandHandler("review_needed", review_needed_command))

    # Start AI Learning System background monitoring
    try:
        start_background_monitoring()
        logger.info("AI Learning System background monitoring started")
    except Exception as e:
        logger.error(f"Failed to start AI Learning System monitoring: {e}")

    application.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    main()
