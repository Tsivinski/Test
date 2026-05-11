"""
Error handler for Telegram bot.
"""
import traceback
from typing import Optional

from telegram import Update
from telegram.ext import CallbackContext
from telegram.error import TelegramError

from src.monitoring.logging import get_logger
from src.bot.handlers.base_handler import BaseHandler
from src.config import SUPER_ADMIN_TELEGRAM_ID

logger = get_logger(__name__)


class ErrorHandler(BaseHandler):
    """Global error handler for the bot."""
    
    def __init__(self):
        super().__init__()
        self.admin_id = SUPER_ADMIN_TELEGRAM_ID
    
    async def handle_error(self, update: Optional[Update], context: CallbackContext) -> None:
        """Handle errors that occur during bot operation."""
        try:
            error = context.error
            
            # Log the error
            self.log_error(update, error)
            
            # Track error metrics
            self.track_metrics("bot_error", "error")
            
            # Send error message to user if possible
            if update and update.effective_message:
                await self.send_user_error_message(update, context, error)
            
            # Notify admin about critical errors
            if self.is_critical_error(error):
                await self.notify_admin(error, update)
                
        except Exception as e:
            # If error handler itself fails, log it
            logger.error(f"Error handler failed: {e}")
    
    def log_error(self, update: Optional[Update], error: Exception) -> None:
        """Log error with context."""
        error_info = {
            'error_type': type(error).__name__,
            'error_message': str(error),
            'traceback': traceback.format_exc()
        }
        
        if update:
            user_context = self.get_user_context(update)
            error_info.update(user_context)
        
        logger.error(f"Bot error: {error}", extra={
            'extra_fields': error_info
        })
    
    async def send_user_error_message(self, update: Update, context: CallbackContext, error: Exception) -> None:
        """Send user-friendly error message to user."""
        try:
            error_message = self.get_user_friendly_error_message(error)
            
            await update.effective_message.reply_text(
                f"❌ <b>Произошла ошибка</b>\n\n"
                f"{error_message}\n\n"
                f"Попробуйте еще раз или обратитесь к администратору.",
                parse_mode='HTML'
            )
            
        except Exception as e:
            logger.error(f"Failed to send user error message: {e}")
    
    def get_user_friendly_error_message(self, error: Exception) -> str:
        """Get user-friendly error message."""
        if isinstance(error, TelegramError):
            if "Bad Request: file is too big" in str(error):
                return "Файл слишком большой. Максимальный размер: 20MB."
            elif "Bad Request: file type not supported" in str(error):
                return "Неподдерживаемый тип файла. Поддерживаются только PDF файлы."
            elif "Bad Request: message is too long" in str(error):
                return "Сообщение слишком длинное. Попробуйте отправить меньший файл."
            else:
                return "Ошибка при обработке сообщения."
        
        elif "ConnectionError" in str(type(error)):
            return "Ошибка соединения. Проверьте интернет-соединение."
        
        elif "TimeoutError" in str(type(error)):
            return "Превышено время ожидания. Попробуйте еще раз."
        
        elif "FileNotFoundError" in str(type(error)):
            return "Файл не найден. Попробуйте отправить файл еще раз."
        
        else:
            return "Внутренняя ошибка системы. Попробуйте позже."
    
    def is_critical_error(self, error: Exception) -> bool:
        """Check if error is critical and requires admin notification."""
        critical_error_types = [
            'DatabaseError',
            'ConnectionError',
            'TimeoutError',
            'MemoryError',
            'SystemError'
        ]
        
        return any(error_type in str(type(error)) for error_type in critical_error_types)
    
    async def notify_admin(self, error: Exception, update: Optional[Update] = None) -> None:
        """Notify admin about critical errors."""
        try:
            if not self.admin_id:
                return
            
            error_message = f"""
🚨 <b>Критическая ошибка в боте</b>

<b>Тип ошибки:</b> {type(error).__name__}
<b>Сообщение:</b> {str(error)}

<b>Контекст:</b>
"""
            
            if update:
                user_context = self.get_user_context(update)
                error_message += f"• Пользователь: {user_context.get('username', 'Неизвестно')} (ID: {user_context.get('user_id', 'Неизвестно')})\n"
                error_message += f"• Команда: {update.message.text if update.message else 'Неизвестно'}\n"
            
            error_message += f"""
<b>Время:</b> {context.bot_data.get('current_time', 'Неизвестно')}

<b>Трассировка:</b>
<code>{traceback.format_exc()[:1000]}</code>
"""
            
            # Send notification to admin
            await context.bot.send_message(
                chat_id=self.admin_id,
                text=error_message,
                parse_mode='HTML'
            )
            
        except Exception as e:
            logger.error(f"Failed to notify admin: {e}")
    
    async def handle_timeout_error(self, update: Update, context: CallbackContext) -> None:
        """Handle timeout errors specifically."""
        try:
            await update.effective_message.reply_text(
                "⏱️ <b>Превышено время ожидания</b>\n\n"
                "Обработка документа заняла слишком много времени.\n"
                "Попробуйте отправить файл еще раз или обратитесь к администратору.",
                parse_mode='HTML'
            )
            
            self.track_metrics("timeout_error", "error")
            
        except Exception as e:
            logger.error(f"Failed to handle timeout error: {e}")
    
    async def handle_file_error(self, update: Update, context: CallbackContext, error: Exception) -> None:
        """Handle file-related errors."""
        try:
            if "file is too big" in str(error):
                await update.effective_message.reply_text(
                    "📁 <b>Файл слишком большой</b>\n\n"
                    "Максимальный размер файла: 20MB\n"
                    "Пожалуйста, отправьте файл меньшего размера.",
                    parse_mode='HTML'
                )
            elif "file type not supported" in str(error):
                await update.effective_message.reply_text(
                    "📄 <b>Неподдерживаемый тип файла</b>\n\n"
                    "Поддерживаются только PDF файлы.\n"
                    "Пожалуйста, отправьте PDF документ.",
                    parse_mode='HTML'
                )
            else:
                await self.send_user_error_message(update, context, error)
            
            self.track_metrics("file_error", "error")
            
        except Exception as e:
            logger.error(f"Failed to handle file error: {e}")
    
    async def handle_database_error(self, update: Update, context: CallbackContext, error: Exception) -> None:
        """Handle database errors."""
        try:
            await update.effective_message.reply_text(
                "🗄️ <b>Ошибка базы данных</b>\n\n"
                "Произошла ошибка при сохранении данных.\n"
                "Попробуйте еще раз или обратитесь к администратору.",
                parse_mode='HTML'
            )
            
            self.track_metrics("database_error", "error")
            
            # Notify admin about database errors
            await self.notify_admin(error, update)
            
        except Exception as e:
            logger.error(f"Failed to handle database error: {e}")
