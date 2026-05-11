"""
User-friendly error messages and error handling utilities
"""

import logging
from typing import Dict, Optional, Any
from enum import Enum

logger = logging.getLogger(__name__)


class ErrorType(Enum):
    """Типы ошибок для маппинга на понятные сообщения"""
    TIMEOUT = "timeout"
    FILE_NOT_FOUND = "file_not_found"
    PERMISSION_DENIED = "permission_denied"
    INVALID_FORMAT = "invalid_format"
    NETWORK_ERROR = "network_error"
    DATABASE_ERROR = "database_error"
    ML_ERROR = "ml_error"
    AUTHENTICATION_ERROR = "authentication_error"
    VALIDATION_ERROR = "validation_error"
    UNKNOWN_ERROR = "unknown_error"


class UserFriendlyErrorHandler:
    """Обработчик ошибок с преобразованием в понятные пользователю сообщения"""
    
    def __init__(self):
        self.error_mappings = {
            # Timeout errors
            "TimeoutError": ErrorType.TIMEOUT,
            "asyncio.TimeoutError": ErrorType.TIMEOUT,
            "requests.exceptions.Timeout": ErrorType.TIMEOUT,
            "subprocess.TimeoutExpired": ErrorType.TIMEOUT,
            
            # File errors
            "FileNotFoundError": ErrorType.FILE_NOT_FOUND,
            "FileExistsError": ErrorType.FILE_NOT_FOUND,
            "IsADirectoryError": ErrorType.FILE_NOT_FOUND,
            "NotADirectoryError": ErrorType.FILE_NOT_FOUND,
            
            # Permission errors
            "PermissionError": ErrorType.PERMISSION_DENIED,
            "OSError": ErrorType.PERMISSION_DENIED,
            
            # Format errors
            "ValueError": ErrorType.INVALID_FORMAT,
            "TypeError": ErrorType.INVALID_FORMAT,
            "KeyError": ErrorType.INVALID_FORMAT,
            "AttributeError": ErrorType.INVALID_FORMAT,
            
            # Network errors
            "ConnectionError": ErrorType.NETWORK_ERROR,
            "requests.exceptions.ConnectionError": ErrorType.NETWORK_ERROR,
            "requests.exceptions.HTTPError": ErrorType.NETWORK_ERROR,
            
            # Database errors
            "sqlite3.Error": ErrorType.DATABASE_ERROR,
            "psycopg2.Error": ErrorType.DATABASE_ERROR,
            "sqlalchemy.exc.SQLAlchemyError": ErrorType.DATABASE_ERROR,
            
            # ML errors
            "torch.cuda.OutOfMemoryError": ErrorType.ML_ERROR,
            "RuntimeError": ErrorType.ML_ERROR,
            
            # Authentication errors
            "AuthenticationError": ErrorType.AUTHENTICATION_ERROR,
            "UnauthorizedError": ErrorType.AUTHENTICATION_ERROR,
        }
        
        self.friendly_messages = {
            ErrorType.TIMEOUT: {
                "message": "⏱️ Обработка заняла слишком много времени",
                "suggestion": "Попробуйте еще раз или загрузите файл меньшего размера",
                "emoji": "⏱️",
                "title": "Превышено время обработки",
                "details": "Система не смогла обработать ваш файл в отведенное время. Это может произойти при загрузке очень больших или сложных PDF файлов.",
                "actions": [
                    "Попробуйте загрузить файл меньшего размера",
                    "Убедитесь, что PDF не содержит много изображений",
                    "Проверьте стабильность интернет-соединения"
                ]
            },
            ErrorType.FILE_NOT_FOUND: {
                "message": "📁 Файл не найден или поврежден",
                "suggestion": "Проверьте, что файл загружен корректно и не поврежден",
                "emoji": "📁",
                "title": "Файл не найден",
                "details": "Система не может найти или прочитать ваш файл. Возможно, файл был поврежден при загрузке или имеет неподдерживаемый формат.",
                "actions": [
                    "Проверьте, что файл загружен полностью",
                    "Убедитесь, что файл не поврежден",
                    "Попробуйте загрузить файл заново"
                ]
            },
            ErrorType.PERMISSION_DENIED: {
                "message": "🔒 Недостаточно прав для обработки файла",
                "suggestion": "Обратитесь к администратору системы",
                "emoji": "🔒",
                "title": "Недостаточно прав",
                "details": "У вас нет необходимых разрешений для выполнения этой операции. Это может быть связано с ограничениями вашего аккаунта.",
                "actions": [
                    "Обратитесь к администратору компании",
                    "Проверьте настройки вашего аккаунта",
                    "Убедитесь, что вы авторизованы в системе"
                ]
            },
            ErrorType.INVALID_FORMAT: {
                "message": "📋 Неверный формат данных в файле",
                "suggestion": "Убедитесь, что файл является корректным PDF-чеком",
                "emoji": "📋",
                "title": "Неверный формат файла",
                "details": "Загруженный файл не соответствует ожидаемому формату. Система поддерживает только PDF файлы с чеками.",
                "actions": [
                    "Убедитесь, что файл имеет расширение .pdf",
                    "Проверьте, что это действительно чек",
                    "Попробуйте отсканировать чек заново"
                ]
            },
            ErrorType.NETWORK_ERROR: {
                "message": "🌐 Проблема с подключением к интернету",
                "suggestion": "Проверьте интернет-соединение и попробуйте снова",
                "emoji": "🌐",
                "title": "Проблема с сетью",
                "details": "Возникла проблема с подключением к интернету или серверу. Это может быть временная проблема с сетью.",
                "actions": [
                    "Проверьте интернет-соединение",
                    "Попробуйте еще раз через несколько минут",
                    "Убедитесь, что ваше устройство подключено к интернету"
                ]
            },
            ErrorType.DATABASE_ERROR: {
                "message": "💾 Ошибка сохранения данных",
                "suggestion": "Попробуйте еще раз через несколько минут",
                "emoji": "💾",
                "title": "Ошибка базы данных",
                "details": "Возникла проблема с сохранением данных в базе. Это может быть временная проблема с сервером.",
                "actions": [
                    "Попробуйте еще раз через несколько минут",
                    "Проверьте, что все данные введены корректно",
                    "Обратитесь к администратору, если проблема повторяется"
                ]
            },
            ErrorType.ML_ERROR: {
                "message": "🧠 Ошибка анализа ИИ",
                "suggestion": "Попробуйте загрузить другой файл или обратитесь к администратору",
                "emoji": "🧠",
                "title": "Ошибка ИИ анализа",
                "details": "Система искусственного интеллекта не смогла проанализировать ваш чек. Это может быть связано с качеством файла или временными проблемами.",
                "actions": [
                    "Попробуйте загрузить файл лучшего качества",
                    "Убедитесь, что весь текст в чеке читаем",
                    "Обратитесь к администратору, если проблема повторяется"
                ]
            },
            ErrorType.AUTHENTICATION_ERROR: {
                "message": "🔐 Ошибка аутентификации",
                "suggestion": "Проверьте правильность введенных данных",
                "emoji": "🔐",
                "title": "Ошибка входа",
                "details": "Не удалось авторизовать вас в системе. Проверьте правильность введенных данных.",
                "actions": [
                    "Проверьте правильность введенного пароля",
                    "Убедитесь, что вы используете правильный аккаунт",
                    "Попробуйте войти заново"
                ]
            },
            ErrorType.VALIDATION_ERROR: {
                "message": "❌ Неверные данные",
                "suggestion": "Проверьте правильность введенной информации",
                "emoji": "❌",
                "title": "Ошибка валидации",
                "details": "Введенные данные не соответствуют требованиям системы. Проверьте правильность заполнения полей.",
                "actions": [
                    "Проверьте правильность введенных данных",
                    "Убедитесь, что все обязательные поля заполнены",
                    "Следуйте инструкциям по заполнению формы"
                ]
            },
            ErrorType.UNKNOWN_ERROR: {
                "message": "❓ Произошла неожиданная ошибка",
                "suggestion": "Попробуйте еще раз или обратитесь к администратору",
                "emoji": "❓",
                "title": "Неожиданная ошибка",
                "details": "Произошла неожиданная ошибка в системе. Наша команда уже уведомлена о проблеме.",
                "actions": [
                    "Попробуйте выполнить действие еще раз",
                    "Обратитесь к администратору системы",
                    "Сохраните скриншот ошибки для технической поддержки"
                ]
            }
        }
    
    def get_error_type(self, error: Exception) -> ErrorType:
        """
        Определяет тип ошибки на основе исключения
        
        Args:
            error: Исключение для анализа
            
        Returns:
            ErrorType: Тип ошибки
        """
        error_name = type(error).__name__
        error_module = type(error).__module__
        full_error_name = f"{error_module}.{error_name}"
        
        # Проверяем полное имя ошибки
        if full_error_name in self.error_mappings:
            return self.error_mappings[full_error_name]
        
        # Проверяем только имя ошибки
        if error_name in self.error_mappings:
            return self.error_mappings[error_name]
        
        # Проверяем по строковому представлению
        error_str = str(error).lower()
        if "timeout" in error_str:
            return ErrorType.TIMEOUT
        elif "not found" in error_str or "no such file" in error_str:
            return ErrorType.FILE_NOT_FOUND
        elif "permission" in error_str or "access denied" in error_str:
            return ErrorType.PERMISSION_DENIED
        elif "connection" in error_str or "network" in error_str:
            return ErrorType.NETWORK_ERROR
        elif "database" in error_str or "sql" in error_str:
            return ErrorType.DATABASE_ERROR
        elif "authentication" in error_str or "unauthorized" in error_str:
            return ErrorType.AUTHENTICATION_ERROR
        elif "validation" in error_str or "invalid" in error_str:
            return ErrorType.VALIDATION_ERROR
        
        return ErrorType.UNKNOWN_ERROR
    
    def get_friendly_message(self, error: Exception, context: Optional[str] = None) -> Dict[str, str]:
        """
        Получает понятное пользователю сообщение об ошибке
        
        Args:
            error: Исключение
            context: Дополнительный контекст ошибки
            
        Returns:
            Dict: Словарь с сообщением, предложением и emoji
        """
        error_type = self.get_error_type(error)
        friendly_info = self.friendly_messages[error_type]
        
        # Логируем техническую информацию для отладки
        logger.error(f"Error occurred: {type(error).__name__}: {str(error)}", 
                    extra={"error_type": error_type.value, "context": context})
        
        return {
            "message": friendly_info["message"],
            "suggestion": friendly_info["suggestion"],
            "emoji": friendly_info["emoji"],
            "error_type": error_type.value
        }
    
    def format_error_for_user(self, error: Exception, context: Optional[str] = None) -> str:
        """
        Форматирует ошибку для отправки пользователю
        
        Args:
            error: Исключение
            context: Дополнительный контекст
            
        Returns:
            str: Отформатированное сообщение для пользователя
        """
        friendly_info = self.get_friendly_message(error, context)
        
        message = f"{friendly_info['emoji']} {friendly_info['message']}"
        if friendly_info['suggestion']:
            message += f"\n\n💡 {friendly_info['suggestion']}"
        
        return message
    
    def get_retry_suggestion(self, error: Exception) -> Optional[str]:
        """
        Получает предложение по повторной попытке для определенных типов ошибок
        
        Args:
            error: Исключение
            
        Returns:
            Optional[str]: Предложение по повторной попытке или None
        """
        error_type = self.get_error_type(error)
        
        retry_suggestions = {
            ErrorType.TIMEOUT: "Попробуйте загрузить файл меньшего размера",
            ErrorType.NETWORK_ERROR: "Проверьте интернет-соединение и попробуйте снова",
            ErrorType.DATABASE_ERROR: "Попробуйте через несколько минут",
            ErrorType.ML_ERROR: "Попробуйте загрузить другой файл",
            ErrorType.UNKNOWN_ERROR: "Попробуйте еще раз через несколько минут"
        }
        
        return retry_suggestions.get(error_type)
    
    def should_retry(self, error: Exception) -> bool:
        """
        Определяет, стоит ли предлагать повторную попытку
        
        Args:
            error: Исключение
            
        Returns:
            bool: True если стоит предложить повторную попытку
        """
        error_type = self.get_error_type(error)
        
        # Не стоит повторять для критических ошибок
        no_retry_types = {
            ErrorType.PERMISSION_DENIED,
            ErrorType.AUTHENTICATION_ERROR,
            ErrorType.VALIDATION_ERROR
        }
        
        return error_type not in no_retry_types
    
    def get_detailed_error_info(self, error: Exception, context: Optional[str] = None) -> Dict[str, Any]:
        """
        Получает детальную информацию об ошибке для отображения пользователю
        
        Args:
            error: Исключение
            context: Дополнительный контекст
            
        Returns:
            Dict: Детальная информация об ошибке
        """
        error_type = self.get_error_type(error)
        friendly_info = self.friendly_messages[error_type]
        
        # Логируем техническую информацию для отладки
        logger.error(f"Error occurred: {type(error).__name__}: {str(error)}", 
                    extra={"error_type": error_type.value, "context": context})
        
        return {
            "error_type": error_type.value,
            "title": friendly_info.get("title", friendly_info["message"]),
            "message": friendly_info["message"],
            "details": friendly_info.get("details", friendly_info["suggestion"]),
            "suggestion": friendly_info["suggestion"],
            "emoji": friendly_info["emoji"],
            "actions": friendly_info.get("actions", []),
            "context": context,
            "timestamp": str(error) if hasattr(error, '__str__') else "Unknown error"
        }
    
    def format_detailed_error_for_user(self, error: Exception, context: Optional[str] = None) -> str:
        """
        Форматирует детальную ошибку для отправки пользователю
        
        Args:
            error: Исключение
            context: Дополнительный контекст
            
        Returns:
            str: Отформатированное детальное сообщение для пользователя
        """
        error_info = self.get_detailed_error_info(error, context)
        
        message = f"{error_info['emoji']} **{error_info['title']}**\n\n"
        message += f"{error_info['details']}\n\n"
        
        if error_info['actions']:
            message += "**💡 Что можно сделать:**\n"
            for i, action in enumerate(error_info['actions'], 1):
                message += f"{i}. {action}\n"
        
        return message


# Глобальный экземпляр обработчика ошибок
error_handler = UserFriendlyErrorHandler()


def get_user_friendly_error(error: Exception, context: Optional[str] = None) -> str:
    """
    Быстрая функция для получения понятного пользователю сообщения об ошибке
    
    Args:
        error: Исключение
        context: Дополнительный контекст
        
    Returns:
        str: Понятное пользователю сообщение
    """
    return error_handler.format_error_for_user(error, context)


def should_retry_operation(error: Exception) -> bool:
    """
    Быстрая функция для определения возможности повторной попытки
    
    Args:
        error: Исключение
        
    Returns:
        bool: True если стоит предложить повторную попытку
    """
    return error_handler.should_retry(error)


def get_detailed_error_info(error: Exception, context: Optional[str] = None) -> Dict[str, Any]:
    """
    Быстрая функция для получения детальной информации об ошибке
    
    Args:
        error: Исключение
        context: Дополнительный контекст
        
    Returns:
        Dict: Детальная информация об ошибке
    """
    return error_handler.get_detailed_error_info(error, context)


def format_detailed_error_for_user(error: Exception, context: Optional[str] = None) -> str:
    """
    Быстрая функция для форматирования детальной ошибки для пользователя
    
    Args:
        error: Исключение
        context: Дополнительный контекст
        
    Returns:
        str: Отформатированное детальное сообщение для пользователя
    """
    return error_handler.format_detailed_error_for_user(error, context)


# Специальные типы ошибок для PDF обработки
USER_FRIENDLY_ERRORS = {
    "file_too_large": {
        "title": "Файл слишком большой",
        "message": "📏 Размер файла превышает максимально допустимый (10 МБ)",
        "details": "Загруженный файл слишком большой для обработки. Максимальный размер файла составляет 10 МБ.",
        "actions": [
            "Сожмите PDF файл с помощью онлайн-компрессора",
            "Разделите большой файл на несколько частей",
            "Попробуйте отсканировать чек в меньшем разрешении"
        ]
    },
    "invalid_pdf": {
        "title": "Неверный формат PDF",
        "message": "📄 Файл не является корректным PDF документом",
        "details": "Загруженный файл поврежден или не является PDF документом. Система может обрабатывать только PDF файлы.",
        "actions": [
            "Убедитесь, что файл имеет расширение .pdf",
            "Попробуйте открыть файл в PDF-ридере",
            "Пересохраните файл в формате PDF"
        ]
    },
    "processing_timeout": {
        "title": "Превышено время обработки",
        "message": "⏰ Обработка файла заняла слишком много времени",
        "details": "Система не смогла обработать ваш файл в отведенное время. Это может произойти с очень большими или сложными файлами.",
        "actions": [
            "Попробуйте загрузить файл меньшего размера",
            "Убедитесь, что PDF не содержит много изображений",
            "Попробуйте еще раз через несколько минут"
        ]
    },
    "network_error": {
        "title": "Проблема с сетью",
        "message": "🌐 Возникла проблема с подключением к интернету",
        "details": "Не удается подключиться к серверу для обработки файла. Проверьте ваше интернет-соединение.",
        "actions": [
            "Проверьте интернет-соединение",
            "Попробуйте еще раз через несколько минут",
            "Убедитесь, что ваш интернет стабилен"
        ]
    },
    "authentication_error": {
        "title": "Ошибка авторизации",
        "message": "🔐 Не удалось авторизовать вас в системе",
        "details": "Возникла проблема с проверкой ваших учетных данных. Убедитесь, что вы правильно авторизованы.",
        "actions": [
            "Проверьте правильность введенного пароля",
            "Убедитесь, что вы используете правильный аккаунт",
            "Попробуйте войти в систему заново"
        ]
    }
}
