"""
Модуль клавиатур для помощи при ошибках.
"""
import logging
from typing import Dict, Any, Optional
from telegram import InlineKeyboardButton, InlineKeyboardMarkup

logger = logging.getLogger(__name__)


class ErrorKeyboardHandler:
    """Обработчик клавиатур для помощи при ошибках."""
    
    def __init__(self):
        self.error_help_actions = {
            "file_too_large": {
                "buttons": [
                    ("🔧 Как сжать PDF", "help_compress_pdf"),
                    ("📏 Требования к файлу", "help_file_requirements"),
                    ("🔄 Попробовать снова", "retry_upload")
                ]
            },
            "invalid_pdf": {
                "buttons": [
                    ("📄 Проверить файл", "help_check_file"),
                    ("🔄 Попробовать другой", "retry_upload"),
                    ("💡 Советы по загрузке", "help_upload_tips")
                ]
            },
            "processing_timeout": {
                "buttons": [
                    ("⏰ Попробовать снова", "retry_upload"),
                    ("📏 Уменьшить размер", "help_compress_pdf"),
                    ("🔄 Другой файл", "upload_new_file")
                ]
            },
            "network_error": {
                "buttons": [
                    ("🌐 Проверить соединение", "help_check_connection"),
                    ("🔄 Попробовать снова", "retry_upload"),
                    ("⏰ Подождать", "wait_and_retry")
                ]
            },
            "authentication_error": {
                "buttons": [
                    ("🔐 Войти заново", "help_reauthorize"),
                    ("👤 Проверить аккаунт", "help_check_account"),
                    ("🆘 Поддержка", "help_support")
                ]
            },
            "database_error": {
                "buttons": [
                    ("🔄 Попробовать снова", "retry_upload"),
                    ("⏰ Подождать", "wait_and_retry"),
                    ("🆘 Поддержка", "help_support")
                ]
            },
            "ml_error": {
                "buttons": [
                    ("🔄 Другой файл", "upload_new_file"),
                    ("💡 Советы по качеству", "help_file_quality"),
                    ("🆘 Поддержка", "help_support")
                ]
            },
            "validation_error": {
                "buttons": [
                    ("📝 Проверить данные", "help_check_data"),
                    ("🔄 Попробовать снова", "retry_upload"),
                    ("💡 Инструкции", "help_instructions")
                ]
            }
        }
    
    def create_error_help_keyboard(self, error_type: str) -> InlineKeyboardMarkup:
        """
        Создание клавиатуры помощи для конкретного типа ошибки.
        
        Args:
            error_type: Тип ошибки
            
        Returns:
            InlineKeyboardMarkup: Клавиатура с кнопками помощи
        """
        if error_type not in self.error_help_actions:
            # Общая клавиатура для неизвестных ошибок
            return self.create_general_help_keyboard()
        
        buttons = self.error_help_actions[error_type]["buttons"]
        keyboard = []
        
        # Добавляем кнопки помощи
        for text, callback_data in buttons:
            keyboard.append([InlineKeyboardButton(text, callback_data=callback_data)])
        
        # Добавляем общие кнопки
        keyboard.append([
            InlineKeyboardButton("🏠 Главное меню", callback_data="nav_main"),
            InlineKeyboardButton("❓ Помощь", callback_data="cmd_help")
        ])
        
        return InlineKeyboardMarkup(keyboard)
    
    def create_general_help_keyboard(self) -> InlineKeyboardMarkup:
        """Создание общей клавиатуры помощи при ошибках."""
        keyboard = [
            [
                InlineKeyboardButton("🔄 Попробовать снова", callback_data="retry_upload"),
                InlineKeyboardButton("💡 Советы", callback_data="help_general_tips")
            ],
            [
                InlineKeyboardButton("🆘 Поддержка", callback_data="help_support"),
                InlineKeyboardButton("❓ Помощь", callback_data="cmd_help")
            ],
            [
                InlineKeyboardButton("🏠 Главное меню", callback_data="nav_main")
            ]
        ]
        return InlineKeyboardMarkup(keyboard)
    
    def create_file_compression_help_keyboard(self) -> InlineKeyboardMarkup:
        """Создание клавиатуры помощи по сжатию файлов."""
        keyboard = [
            [
                InlineKeyboardButton("📏 Онлайн-компрессор", callback_data="help_online_compressor"),
                InlineKeyboardButton("💡 Советы по сжатию", callback_data="help_compression_tips")
            ],
            [
                InlineKeyboardButton("🔄 Попробовать снова", callback_data="retry_upload"),
                InlineKeyboardButton("🏠 Главное меню", callback_data="nav_main")
            ]
        ]
        return InlineKeyboardMarkup(keyboard)
    
    def create_file_quality_help_keyboard(self) -> InlineKeyboardMarkup:
        """Создание клавиатуры помощи по качеству файлов."""
        keyboard = [
            [
                InlineKeyboardButton("📸 Советы по сканированию", callback_data="help_scanning_tips"),
                InlineKeyboardButton("📄 Требования к PDF", callback_data="help_pdf_requirements")
            ],
            [
                InlineKeyboardButton("🔄 Попробовать снова", callback_data="retry_upload"),
                InlineKeyboardButton("🏠 Главное меню", callback_data="nav_main")
            ]
        ]
        return InlineKeyboardMarkup(keyboard)
    
    def create_support_keyboard(self) -> InlineKeyboardMarkup:
        """Создание клавиатуры поддержки."""
        keyboard = [
            [
                InlineKeyboardButton("📞 Связаться с поддержкой", callback_data="help_contact_support"),
                InlineKeyboardButton("📋 Отправить отчет", callback_data="help_send_report")
            ],
            [
                InlineKeyboardButton("❓ FAQ", callback_data="cmd_faq"),
                InlineKeyboardButton("💡 Общие советы", callback_data="help_general_tips")
            ],
            [
                InlineKeyboardButton("🏠 Главное меню", callback_data="nav_main")
            ]
        ]
        return InlineKeyboardMarkup(keyboard)
    
    def create_retry_keyboard(self, error_type: str = "general") -> InlineKeyboardMarkup:
        """Создание клавиатуры для повторной попытки."""
        keyboard = [
            [
                InlineKeyboardButton("🔄 Попробовать снова", callback_data="retry_upload"),
                InlineKeyboardButton("📤 Загрузить другой файл", callback_data="upload_new_file")
            ]
        ]
        
        # Добавляем специфичные для ошибки кнопки
        if error_type == "file_too_large":
            keyboard.insert(0, [
                InlineKeyboardButton("🔧 Сжать файл", callback_data="help_compress_pdf")
            ])
        elif error_type == "invalid_pdf":
            keyboard.insert(0, [
                InlineKeyboardButton("📄 Проверить файл", callback_data="help_check_file")
            ])
        
        keyboard.append([
            InlineKeyboardButton("🏠 Главное меню", callback_data="nav_main")
        ])
        
        return InlineKeyboardMarkup(keyboard)


# Глобальный экземпляр
error_keyboard_handler = ErrorKeyboardHandler()


def create_error_help_keyboard(error_type: str) -> InlineKeyboardMarkup:
    """
    Функция для создания клавиатуры помощи при ошибке.
    
    Args:
        error_type: Тип ошибки
        
    Returns:
        InlineKeyboardMarkup: Клавиатура с кнопками помощи
    """
    return error_keyboard_handler.create_error_help_keyboard(error_type)


def create_general_help_keyboard() -> InlineKeyboardMarkup:
    """Функция для создания общей клавиатуры помощи."""
    return error_keyboard_handler.create_general_help_keyboard()


def create_file_compression_help_keyboard() -> InlineKeyboardMarkup:
    """Функция для создания клавиатуры помощи по сжатию файлов."""
    return error_keyboard_handler.create_file_compression_help_keyboard()


def create_file_quality_help_keyboard() -> InlineKeyboardMarkup:
    """Функция для создания клавиатуры помощи по качеству файлов."""
    return error_keyboard_handler.create_file_quality_help_keyboard()


def create_support_keyboard() -> InlineKeyboardMarkup:
    """Функция для создания клавиатуры поддержки."""
    return error_keyboard_handler.create_support_keyboard()


def create_retry_keyboard(error_type: str = "general") -> InlineKeyboardMarkup:
    """Функция для создания клавиатуры повторной попытки."""
    return error_keyboard_handler.create_retry_keyboard(error_type)


def send_user_friendly_error(
    update, 
    context, 
    error_type: str, 
    error_message: str = None,
    show_keyboard: bool = True
) -> bool:
    """
    Отправка дружелюбного сообщения об ошибке с кнопками помощи.
    
    Args:
        update: Telegram update
        context: Callback context
        error_type: Тип ошибки
        error_message: Дополнительное сообщение об ошибке
        show_keyboard: Показывать ли клавиатуру помощи
        
    Returns:
        bool: True если сообщение отправлено успешно
    """
    try:
        from src.utils.user_friendly_errors import USER_FRIENDLY_ERRORS
        
        # Получаем информацию об ошибке
        error_info = USER_FRIENDLY_ERRORS.get(error_type, {
            "title": "Произошла ошибка",
            "message": "❓ Возникла неожиданная проблема",
            "details": "Попробуйте еще раз или обратитесь к администратору.",
            "actions": ["Попробуйте еще раз", "Обратитесь к администратору"]
        })
        
        # Формируем сообщение
        message = f"{error_info['message']}\n\n"
        message += f"**{error_info['title']}**\n\n"
        message += f"{error_info['details']}\n\n"
        
        if error_info.get('actions'):
            message += "**💡 Что можно сделать:**\n"
            for i, action in enumerate(error_info['actions'], 1):
                message += f"{i}. {action}\n"
        
        if error_message:
            message += f"\n**Дополнительная информация:**\n{error_message}"
        
        # Отправляем сообщение
        if show_keyboard:
            keyboard = create_error_help_keyboard(error_type)
            update.message.reply_text(
                message, 
                parse_mode='Markdown',
                reply_markup=keyboard
            )
        else:
            update.message.reply_text(message, parse_mode='Markdown')
        
        logger.info(f"User-friendly error sent: {error_type}")
        return True
        
    except Exception as e:
        logger.error(f"Failed to send user-friendly error: {e}")
        # Fallback к простому сообщению
        try:
            update.message.reply_text(
                "❌ Произошла ошибка. Попробуйте еще раз или обратитесь к администратору.",
                reply_markup=create_general_help_keyboard()
            )
            return True
        except:
            return False
