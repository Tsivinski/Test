"""
Celery tasks for notifications
"""

import logging
from typing import Dict, Any, Optional

from src.celery_app import task

logger = logging.getLogger(__name__)


@task(bind=True, max_retries=3, default_retry_delay=30)
def send_telegram_notification(self, user_id: int, message: str, parse_mode: str = 'HTML') -> bool:
    """
    Отправка уведомления пользователю в Telegram
    
    Args:
        user_id: ID пользователя в Telegram
        message: Текст сообщения
        parse_mode: Режим парсинга (HTML, Markdown)
        
    Returns:
        bool: True если уведомление отправлено
    """
    try:
        from src.bot import send_message_to_user
        
        success = send_message_to_user(user_id, message, parse_mode)
        
        if success:
            logger.info(f"Notification sent to user {user_id}")
        else:
            logger.warning(f"Failed to send notification to user {user_id}")
        
        return success
        
    except Exception as e:
        logger.error(f"Failed to send notification to user {user_id}: {e}")
        
        # Retry if possible
        if self.request.retries < self.max_retries:
            logger.info(f"Retrying notification (attempt {self.request.retries + 1})")
            raise self.retry(countdown=30)
        
        return False


@task(bind=True)
def send_processing_complete_notification(self, user_id: int, result: Dict[str, Any]) -> bool:
    """
    Уведомление о завершении обработки PDF
    
    Args:
        user_id: ID пользователя
        result: Результаты обработки
        
    Returns:
        bool: True если уведомление отправлено
    """
    try:
        # Format message based on result
        if result.get('success', False):
            authenticity = result.get('authenticity', 'Неизвестно')
            probability = result.get('probability', 0.0)
            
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
🔍 <b>Модель:</b> {result.get('model_used', 'Неизвестно')}
⏱️ <b>Время обработки:</b> {result.get('processing_time', 0):.1f}с
            """.strip()
        else:
            error_msg = result.get('user_friendly_error', 'Произошла ошибка при обработке')
            message = f"""
❌ <b>Ошибка обработки</b>

{error_msg}

💡 Попробуйте загрузить файл еще раз
            """.strip()
        
        # Schedule notification asynchronously (do not block worker)
        async_result = send_telegram_notification.apply_async((user_id, message))
        return bool(async_result and getattr(async_result, "id", None))
        
    except Exception as e:
        logger.error(f"Failed to send processing complete notification: {e}")
        return False


@task(bind=True)
def send_admin_alert(self, alert_type: str, message: str, data: Dict[str, Any] = None) -> bool:
    """
    Отправка алерта администратору
    
    Args:
        alert_type: Тип алерта
        message: Сообщение
        data: Дополнительные данные
        
    Returns:
        bool: True если алерт отправлен
    """
    try:
        from src.config import SUPER_ADMIN_TELEGRAM_ID
        
        if not SUPER_ADMIN_TELEGRAM_ID:
            logger.warning("No admin Telegram ID configured")
            return False
        
        # Format admin message
        admin_message = f"""
🚨 <b>Алерт системы</b>

📋 <b>Тип:</b> {alert_type}
📝 <b>Сообщение:</b> {message}
        """.strip()
        
        if data:
            admin_message += f"\n\n📊 <b>Данные:</b>\n"
            for key, value in data.items():
                admin_message += f"• {key}: {value}\n"
        
        async_result = send_telegram_notification.apply_async((SUPER_ADMIN_TELEGRAM_ID, admin_message))
        return bool(async_result and getattr(async_result, "id", None))
        
    except Exception as e:
        logger.error(f"Failed to send admin alert: {e}")
        return False


@task(bind=True)
def send_batch_notifications(self, notifications: list) -> int:
    """
    Отправка пакетных уведомлений
    
    Args:
        notifications: Список уведомлений
        
    Returns:
        int: Количество отправленных уведомлений
    """
    try:
        sent_count = 0
        
        for notification in notifications:
            user_id = notification.get('user_id')
            message = notification.get('message')
            
            if user_id and message:
                async_result = send_telegram_notification.apply_async((user_id, message))
                if async_result and getattr(async_result, "id", None):
                    sent_count += 1
        
        logger.info(f"Sent {sent_count}/{len(notifications)} batch notifications")
        return sent_count
        
    except Exception as e:
        logger.error(f"Failed to send batch notifications: {e}")
        return 0
