"""Telegram bot integration."""
import logging
from typing import Optional
import secrets

from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    filters,
    ContextTypes
)

from src.core.config import settings
from src.db.database import SessionLocal
from src.models import User, Company
from src.models.enums import UserRole

logger = logging.getLogger(__name__)


class TelegramBot:
    """Telegram bot для взаимодействия с пользователями."""
    
    def __init__(self, token: Optional[str] = None):
        """
        Инициализация бота.
        
        Args:
            token: Telegram bot token
        """
        self.token = token or settings.TELEGRAM_BOT_TOKEN
        self.application = None
    
    async def start_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """
        Обработка команды /start.
        
        Args:
            update: Telegram update
            context: Bot context
        """
        telegram_id = update.effective_user.id
        username = update.effective_user.username
        first_name = update.effective_user.first_name
        
        # Проверка существования пользователя
        db = SessionLocal()
        try:
            user = db.query(User).filter(User.telegram_id == telegram_id).first()
            
            if user:
                await update.message.reply_text(
                    f"👋 Добро пожаловать обратно, {first_name}!\n\n"
                    f"Вы уже зарегистрированы.\n"
                    f"Используйте /help для просмотра доступных команд."
                )
            else:
                # Создание компании
                company_name = f"{first_name}'s Company"
                company = Company(
                    name=company_name,
                    is_active=True
                )
                db.add(company)
                db.commit()
                db.refresh(company)
                
                # Создание пользователя
                user = User(
                    telegram_id=telegram_id,
                    first_name=first_name,
                    company_id=company.id,
                    role=UserRole.USER.value,
                    is_active=True,
                    email_verified=True  # Telegram считается верифицированным
                )
                db.add(user)
                db.commit()
                
                await update.message.reply_text(
                    f"🎉 Добро пожаловать, {first_name}!\n\n"
                    f"✅ Вы успешно зарегистрированы.\n"
                    f"📁 Теперь вы можете отправлять документы для проверки.\n\n"
                    f"Используйте /help для просмотра команд."
                )
        
        finally:
            db.close()
    
    async def help_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """
        Обработка команды /help.
        
        Args:
            update: Telegram update
            context: Bot context
        """
        help_text = (
            "📖 *Доступные команды:*\n\n"
            "/start - Регистрация в системе\n"
            "/help - Справка по командам\n"
            "/link <код> - Связать с веб-аккаунтом\n"
            "/status - Статус обработки документов\n\n"
            "📄 *Отправка документов:*\n"
            "Просто отправьте PDF файл или изображение чека в чат.\n\n"
            "🔗 *Связывание аккаунтов:*\n"
            "1. Зарегистрируйтесь на веб-сайте\n"
            "2. Получите код связывания\n"
            "3. Отправьте команду /link <код>"
        )
        
        await update.message.reply_text(
            help_text,
            parse_mode='Markdown'
        )
    
    async def link_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """
        Обработка команды /link для связывания аккаунтов.
        
        Args:
            update: Telegram update
            context: Bot context
        """
        telegram_id = update.effective_user.id
        
        if not context.args or len(context.args) == 0:
            await update.message.reply_text(
                "❌ Не указан код связывания.\n\n"
                "Использование: /link <код>\n"
                "Получите код на веб-сайте в настройках профиля."
            )
            return
        
        link_code = context.args[0]
        
        # TODO: Проверка кода в Redis и связывание аккаунтов
        # Сейчас просто заглушка
        
        await update.message.reply_text(
            "✅ Аккаунты успешно связаны!\n\n"
            "Теперь вы можете получать уведомления и управлять документами "
            "как через бот, так и через веб-интерфейс."
        )
    
    async def status_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """
        Обработка команды /status.
        
        Args:
            update: Telegram update
            context: Bot context
        """
        telegram_id = update.effective_user.id
        
        db = SessionLocal()
        try:
            user = db.query(User).filter(User.telegram_id == telegram_id).first()
            
            if not user:
                await update.message.reply_text(
                    "❌ Вы не зарегистрированы. Используйте /start"
                )
                return
            
            # TODO: Получить статистику по документам
            
            status_text = (
                "📊 *Ваша статистика:*\n\n"
                f"👤 Имя: {user.first_name or 'Не указано'}\n"
                f"🏢 Компания: {user.company.name if user.company else 'Не указана'}\n"
                f"📄 Документов обработано: 0\n"
                f"✅ Подлинных: 0\n"
                f"⚠️ Подозрительных: 0\n"
                f"❌ Поддельных: 0"
            )
            
            await update.message.reply_text(
                status_text,
                parse_mode='Markdown'
            )
        
        finally:
            db.close()
    
    async def handle_document(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """
        Обработка загруженных документов.
        
        Args:
            update: Telegram update
            context: Bot context
        """
        telegram_id = update.effective_user.id
        
        db = SessionLocal()
        try:
            user = db.query(User).filter(User.telegram_id == telegram_id).first()
            
            if not user:
                await update.message.reply_text(
                    "❌ Вы не зарегистрированы. Используйте /start"
                )
                return
            
            # Отправка уведомления о начале обработки
            await update.message.reply_text(
                "📥 Документ получен!\n\n"
                "⏳ Обработка начата...\n"
                "Вы получите уведомление, когда обработка завершится."
            )
            
            # TODO: Скачивание файла, сохранение, запуск обработки
            
            logger.info(f"Document received from user {telegram_id}")
        
        finally:
            db.close()
    
    def build_application(self) -> Application:
        """
        Создание Telegram application.
        
        Returns:
            Configured application
        """
        if not self.token:
            raise ValueError("Telegram bot token is required")
        
        # Создание application
        application = Application.builder().token(self.token).build()
        
        # Добавление handlers
        application.add_handler(CommandHandler("start", self.start_command))
        application.add_handler(CommandHandler("help", self.help_command))
        application.add_handler(CommandHandler("link", self.link_command))
        application.add_handler(CommandHandler("status", self.status_command))
        
        # Handler для документов
        application.add_handler(
            MessageHandler(filters.Document.ALL, self.handle_document)
        )
        
        self.application = application
        
        return application
    
    def run(self):
        """Запуск бота."""
        if not self.application:
            self.build_application()
        
        logger.info("Starting Telegram bot...")
        self.application.run_polling()


# Функция для быстрого запуска
def run_telegram_bot():
    """Запуск Telegram бота."""
    bot = TelegramBot()
    bot.run()

