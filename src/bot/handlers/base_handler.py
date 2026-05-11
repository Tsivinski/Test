"""
Base handler class for Telegram bot.
"""
import logging
from abc import ABC, abstractmethod
from typing import Any, Dict, Optional

from telegram import Update
from telegram.ext import CallbackContext

from src.monitoring.logging import get_logger
from src.monitoring.metrics import metrics
from src.bot.services.user_service import UserService
from src.bot.services.company_service import CompanyService

logger = get_logger(__name__)


class BaseHandler(ABC):
    """Base class for all bot handlers."""
    
    def __init__(self):
        self.user_service = UserService()
        self.company_service = CompanyService()
        self.logger = logger
    
    @abstractmethod
    async def handle(self, update: Update, context: CallbackContext) -> None:
        """Handle the update."""
        pass
    
    def log_user_action(self, update: Update, action: str, **kwargs):
        """Log user action with context."""
        user_id = update.effective_user.id if update.effective_user else None
        username = update.effective_user.username if update.effective_user else None
        
        self.logger.info(f"User action: {action}", extra={
            'extra_fields': {
                'user_id': user_id,
                'username': username,
                'action': action,
                **kwargs
            }
        })
    
    def track_metrics(self, action: str, status: str = "success"):
        """Track metrics for bot actions."""
        metrics.record_bot_message(action, status)
    
    async def send_error_message(self, update: Update, context: CallbackContext, error: str):
        """Send error message to user."""
        try:
            await update.message.reply_text(
                f"❌ Произошла ошибка: {error}\n\n"
                "Попробуйте еще раз или обратитесь к администратору."
            )
        except Exception as e:
            self.logger.error(f"Failed to send error message: {e}")
    
    async def send_help_message(self, update: Update, context: CallbackContext):
        """Send help message to user."""
        help_text = """
🤖 <b>PDF Check Auth Bot</b>

<b>Основные команды:</b>
/start - Начать работу с ботом
/register - Регистрация в системе
/help - Показать это сообщение
/my_checks - Мои чеки
/my_stats - Моя статистика
/my_dashboard - Панель управления

<b>Работа с чеками:</b>
Просто отправьте PDF файл чека для анализа

<b>Админские команды:</b>
/admin_stats - Статистика системы
/admin_users - Список пользователей
/admin_companies - Список компаний
"""
        
        try:
            await update.message.reply_text(help_text, parse_mode='HTML')
        except Exception as e:
            self.logger.error(f"Failed to send help message: {e}")
    
    def get_user_context(self, update: Update) -> Dict[str, Any]:
        """Get user context from update."""
        user = update.effective_user
        if not user:
            return {}
        
        return {
            'user_id': user.id,
            'username': user.username,
            'first_name': user.first_name,
            'last_name': user.last_name,
            'is_bot': user.is_bot
        }
