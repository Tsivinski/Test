"""
Модуль контекстных подсказок для Telegram бота.
"""
import logging
from typing import Dict, Any, Optional
from telegram import Update
from telegram.ext import CallbackContext

logger = logging.getLogger(__name__)


# Словарь контекстных подсказок
CONTEXTUAL_TIPS = {
    # Первая загрузка
    "first_upload": {
        "title": "💡 Первая загрузка",
        "message": "Это ваш первый чек! После анализа вы сможете просмотреть статистику и управлять чеками через меню.",
        "emoji": "🎉"
    },
    
    # После загрузки
    "after_upload": {
        "title": "✅ Чек обработан",
        "message": "Результат анализа готов! Вы можете загрузить еще один чек или посмотреть статистику.",
        "emoji": "📊"
    },
    
    # Регистрация
    "registration_start": {
        "title": "📝 Начало регистрации",
        "message": "Давайте создадим ваш аккаунт! Введите имя, фамилию, название компании и пароль.",
        "emoji": "👤"
    },
    
    # Управление компанией
    "company_management": {
        "title": "🏢 Управление компанией",
        "message": "Вы можете создавать новые компании, переключаться между ними и управлять участниками.",
        "emoji": "⚙️"
    },
    
    # Результаты анализа
    "result_authentic": {
        "title": "✅ Подлинный чек",
        "message": "Отлично! Чек прошел проверку подлинности. Все данные корректны.",
        "emoji": "🎯"
    },
    
    "result_suspicious": {
        "title": "⚠️ Подозрительный чек",
        "message": "Чек требует дополнительной проверки. Рекомендуем сравнить с оригиналом или обратиться в банк.",
        "emoji": "🔍"
    },
    
    "result_error": {
        "title": "❌ Ошибка обработки",
        "message": "Не удалось обработать чек. Проверьте качество файла и попробуйте еще раз.",
        "emoji": "🔄"
    },
    
    # Статистика
    "stats_empty": {
        "title": "📊 Пустая статистика",
        "message": "У вас пока нет обработанных чеков. Загрузите первый чек для начала работы!",
        "emoji": "📤"
    },
    
    "stats_good": {
        "title": "📈 Хорошая статистика",
        "message": "Отличная работа! Продолжайте загружать чеки для поддержания точности анализа.",
        "emoji": "🏆"
    },
    
    # Достижения
    "achievement_unlocked": {
        "title": "🏆 Новое достижение!",
        "message": "Поздравляем! Вы получили новое достижение. Проверьте свой прогресс в меню.",
        "emoji": "🎉"
    },
    
    # Ошибки
    "file_too_large": {
        "title": "📁 Файл слишком большой",
        "message": "Размер файла превышает 10 МБ. Сожмите PDF или используйте другой файл.",
        "emoji": "📏"
    },
    
    "invalid_format": {
        "title": "📄 Неподдерживаемый формат",
        "message": "Поддерживаются только PDF файлы. Конвертируйте ваш документ в PDF и попробуйте снова.",
        "emoji": "🔄"
    },
    
    "processing_timeout": {
        "title": "⏰ Превышено время обработки",
        "message": "Обработка заняла слишком много времени. Попробуйте файл меньшего размера или лучше качества.",
        "emoji": "⏱️"
    },
    
    # Советы по улучшению
    "improvement_tips": {
        "title": "💡 Советы для лучших результатов",
        "message": "• Сканируйте в высоком разрешении\n• Убедитесь, что весь текст читаем\n• Избегайте теней и бликов",
        "emoji": "✨"
    },
    
    # Навигация
    "navigation_help": {
        "title": "🧭 Навигация",
        "message": "Используйте кнопки меню для быстрого доступа к функциям. Все команды также доступны через /",
        "emoji": "🎯"
    },
    
    # Уведомления
    "notifications_info": {
        "title": "🔔 Уведомления",
        "message": "Настройте уведомления для получения важных обновлений о ваших чеках и системе.",
        "emoji": "⚙️"
    }
}


class ContextualTipHandler:
    """Обработчик контекстных подсказок."""
    
    def __init__(self):
        self.sent_tips = {}  # Кэш отправленных подсказок
    
    def send_contextual_tip(
        self, 
        update: Update, 
        context: CallbackContext, 
        tip_key: str,
        user_id: Optional[int] = None,
        force: bool = False
    ) -> bool:
        """
        Отправка контекстной подсказки.
        
        Args:
            update: Telegram update
            context: Callback context
            tip_key: Ключ подсказки из CONTEXTUAL_TIPS
            user_id: ID пользователя (опционально)
            force: Принудительная отправка (игнорирует кэш)
            
        Returns:
            bool: True если подсказка отправлена успешно
        """
        if tip_key not in CONTEXTUAL_TIPS:
            logger.warning(f"Unknown tip key: {tip_key}")
            return False
        
        # Получаем ID пользователя
        if user_id is None:
            user_id = update.effective_user.id
        
        # Проверяем, не отправляли ли уже эту подсказку
        tip_cache_key = f"{user_id}_{tip_key}"
        if not force and tip_cache_key in self.sent_tips:
            return False
        
        try:
            tip_info = CONTEXTUAL_TIPS[tip_key]
            
            # Формируем сообщение
            message = f"{tip_info['emoji']} **{tip_info['title']}**\n\n{tip_info['message']}"
            
            # Отправляем сообщение
            if update.message:
                update.message.reply_text(message, parse_mode='Markdown')
            elif update.callback_query:
                update.callback_query.message.reply_text(message, parse_mode='Markdown')
            
            # Кэшируем отправленную подсказку
            self.sent_tips[tip_cache_key] = True
            
            logger.info(f"Contextual tip sent: {tip_key} to user {user_id}")
            return True
            
        except Exception as e:
            logger.error(f"Failed to send contextual tip {tip_key}: {e}")
            return False
    
    def send_tip_after_delay(
        self, 
        context: CallbackContext, 
        tip_key: str, 
        user_id: int, 
        delay: int = 5
    ) -> bool:
        """
        Отправка подсказки с задержкой.
        
        Args:
            context: Callback context
            tip_key: Ключ подсказки
            user_id: ID пользователя
            delay: Задержка в секундах
            
        Returns:
            bool: True если задача запланирована
        """
        try:
            def delayed_tip(context):
                # Создаем фиктивный update для отправки
                class MockUpdate:
                    def __init__(self, user_id):
                        self.effective_user = type('User', (), {'id': user_id})()
                
                mock_update = MockUpdate(user_id)
                self.send_contextual_tip(mock_update, context, tip_key, user_id)
            
            # Планируем отправку
            context.job_queue.run_once(delayed_tip, delay)
            return True
            
        except Exception as e:
            logger.error(f"Failed to schedule delayed tip {tip_key}: {e}")
            return False
    
    def clear_tip_cache(self, user_id: int = None):
        """
        Очистка кэша подсказок.
        
        Args:
            user_id: ID пользователя (если None, очищает весь кэш)
        """
        if user_id:
            # Удаляем подсказки конкретного пользователя
            keys_to_remove = [key for key in self.sent_tips.keys() if key.startswith(f"{user_id}_")]
            for key in keys_to_remove:
                del self.sent_tips[key]
        else:
            # Очищаем весь кэш
            self.sent_tips.clear()
    
    def get_available_tips(self) -> list:
        """
        Получение списка доступных подсказок.
        
        Returns:
            list: Список ключей подсказок
        """
        return list(CONTEXTUAL_TIPS.keys())
    
    def get_tip_info(self, tip_key: str) -> Optional[Dict[str, Any]]:
        """
        Получение информации о подсказке.
        
        Args:
            tip_key: Ключ подсказки
            
        Returns:
            Dict с информацией о подсказке или None
        """
        return CONTEXTUAL_TIPS.get(tip_key)


# Глобальный экземпляр обработчика
tip_handler = ContextualTipHandler()


def send_contextual_tip(
    update: Update, 
    context: CallbackContext, 
    tip_key: str,
    user_id: Optional[int] = None,
    force: bool = False
) -> bool:
    """
    Функция для отправки контекстной подсказки.
    
    Args:
        update: Telegram update
        context: Callback context
        tip_key: Ключ подсказки
        user_id: ID пользователя
        force: Принудительная отправка
        
    Returns:
        bool: True если подсказка отправлена
    """
    return tip_handler.send_contextual_tip(update, context, tip_key, user_id, force)


def send_delayed_tip(
    context: CallbackContext, 
    tip_key: str, 
    user_id: int, 
    delay: int = 5
) -> bool:
    """
    Функция для отправки подсказки с задержкой.
    
    Args:
        context: Callback context
        tip_key: Ключ подсказки
        user_id: ID пользователя
        delay: Задержка в секундах
        
    Returns:
        bool: True если задача запланирована
    """
    return tip_handler.send_tip_after_delay(context, tip_key, user_id, delay)


def get_contextual_tip(tip_key: str) -> Optional[Dict[str, Any]]:
    """
    Получение контекстной подсказки по ключу.
    
    Args:
        tip_key: Ключ подсказки
        
    Returns:
        Dict с информацией о подсказке или None
    """
    return tip_handler.get_tip_info(tip_key)


# Функции для конкретных ситуаций
def send_first_upload_tip(update: Update, context: CallbackContext) -> bool:
    """Отправка подсказки для первой загрузки."""
    return send_contextual_tip(update, context, "first_upload")


def send_after_upload_tip(update: Update, context: CallbackContext) -> bool:
    """Отправка подсказки после загрузки."""
    return send_contextual_tip(update, context, "after_upload")


def send_registration_tip(update: Update, context: CallbackContext) -> bool:
    """Отправка подсказки при регистрации."""
    return send_contextual_tip(update, context, "registration_start")


def send_result_tip(update: Update, context: CallbackContext, result_type: str) -> bool:
    """
    Отправка подсказки по результату анализа.
    
    Args:
        update: Telegram update
        context: Callback context
        result_type: Тип результата (authentic, suspicious, error)
        
    Returns:
        bool: True если подсказка отправлена
    """
    tip_key = f"result_{result_type}"
    return send_contextual_tip(update, context, tip_key)


def send_error_tip(update: Update, context: CallbackContext, error_type: str) -> bool:
    """
    Отправка подсказки при ошибке.
    
    Args:
        update: Telegram update
        context: Callback context
        error_type: Тип ошибки
        
    Returns:
        bool: True если подсказка отправлена
    """
    return send_contextual_tip(update, context, error_type)


def send_improvement_tip(update: Update, context: CallbackContext) -> bool:
    """Отправка подсказки с советами по улучшению."""
    return send_contextual_tip(update, context, "improvement_tips")


def send_achievement_tip(update: Update, context: CallbackContext) -> bool:
    """Отправка подсказки о новом достижении."""
    return send_contextual_tip(update, context, "achievement_unlocked")
