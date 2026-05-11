"""
Celery tasks for PDF processing
"""

import os
import logging
import time
from typing import Dict, Any, Optional

# Optional Celery imports
try:
    from celery import current_task
    from celery.exceptions import Retry
    CELERY_AVAILABLE = True
except ImportError:
    CELERY_AVAILABLE = False
    current_task = None
    Retry = Exception

# Try to import task decorator, with fallback
try:
    from src.celery_app import task
    if task is None:
        raise AttributeError("task is None")
except (ImportError, AttributeError):
    # Fallback: create a no-op decorator if Celery is not available
    def task(*args, **kwargs):
        """No-op decorator when Celery is not available"""
        def decorator(func):
            return func
        if args and callable(args[0]):
            return args[0]  # Called as @task without parentheses
        return decorator
    CELERY_AVAILABLE = False

from src.parsers.advanced_parser import extract_features_and_verdicts
from src.parsers.simple_pdf_processor import simple_extract_features_and_verdicts
from src.utils.user_friendly_errors import get_user_friendly_error
from src.utils.redis_client import get_redis_client
from src.bot.ui.progress_indicators import create_progress_message

logger = logging.getLogger(__name__)


def send_progress_update(user_id: int, stage: str, progress: float, message: str = ""):
    """
    Отправка обновления прогресса через Redis pub/sub.
    
    Args:
        user_id: ID пользователя
        stage: Этап обработки
        progress: Прогресс (0.0-1.0)
        message: Дополнительное сообщение
    """
    try:
        redis_client = get_redis_client()
        if redis_client and redis_client.is_healthy():
            progress_data = {
                'user_id': user_id,
                'stage': stage,
                'progress': progress,
                'message': message,
                'timestamp': time.time()
            }
            
            # Отправляем через Redis pub/sub
            redis_client.publish(f'pdf_progress_{user_id}', str(progress_data))
            logger.debug(f"Progress update sent for user {user_id}: {stage} - {progress}")
            
    except Exception as e:
        logger.error(f"Failed to send progress update: {e}")


def update_processing_progress(task_instance, stage: str, progress: float, message: str = ""):
    """
    Обновление прогресса обработки PDF.
    
    Args:
        task_instance: Экземпляр задачи Celery
        stage: Этап обработки
        progress: Прогресс (0.0-1.0)
        message: Дополнительное сообщение
    """
    try:
        # Обновляем состояние задачи
        task_instance.update_state(
            state='PROGRESS',
            meta={'stage': stage, 'progress': progress, 'message': message}
        )
        
        # Отправляем обновление через Redis
        chat_id = getattr(task_instance, "telegram_chat_id", None) or getattr(
            task_instance, "user_id", None
        )
        if chat_id:
            send_progress_update(int(chat_id), stage, progress, message)
            
    except Exception as e:
        logger.error(f"Failed to update processing progress: {e}")


@task(bind=True, max_retries=3, default_retry_delay=60)
def process_pdf_async(
    self, file_path: str, db_user_id: int, company_id: int, telegram_chat_id: int
) -> Dict[str, Any]:
    """
    Асинхронная обработка PDF файла

    Args:
        file_path: Путь к PDF файлу
        db_user_id: PK пользователя в БД (users.id)
        company_id: ID компании
        telegram_chat_id: Telegram chat id для прогресса/уведомлений
    """
    try:
        t0 = time.time()
        logger.info(
            "Starting PDF processing db_user_id=%s telegram_chat_id=%s file=%s",
            db_user_id,
            telegram_chat_id,
            file_path,
        )

        self.telegram_chat_id = telegram_chat_id
        self.user_id = telegram_chat_id
        
        # Update task status - Загрузка файла
        update_processing_progress(self, 'upload', 0.1, 'Проверяю файл...')
        
        # Check if file exists
        if not os.path.exists(file_path):
            raise FileNotFoundError(f"PDF file not found: {file_path}")
        
        # Update progress - Извлечение данных
        update_processing_progress(self, 'extract', 0.2, 'Извлекаю данные из PDF...')
        
        # Try advanced parser first
        try:
            fields, metadata, features, verdicts = extract_features_and_verdicts(file_path)
            parser_used = 'advanced'
            
            # Update progress - Анализ ИИ
            update_processing_progress(self, 'analyze', 0.5, 'Анализирую с помощью ИИ...')
            logger.info("Advanced parser completed successfully")
            
        except Exception as e:
            logger.warning(f"Advanced parser failed: {e}, trying simple parser")
            
            # Update progress - Fallback парсер
            update_processing_progress(self, 'extract', 0.3, 'Использую упрощенный режим...')
            
            # Fallback to simple parser
            fields, metadata, features, verdicts = simple_extract_features_and_verdicts(file_path)
            parser_used = 'simple'
            logger.info("Simple parser completed successfully")
        
        # Update progress - Проверка подлинности
        update_processing_progress(self, 'verify', 0.7, 'Проверяю подлинность...')
        
        # Process results
        result = {
            "success": True,
            "file_path": file_path,
            "db_user_id": db_user_id,
            "telegram_chat_id": telegram_chat_id,
            "company_id": company_id,
            "fields": fields,
            "metadata": metadata,
            "features": features,
            "verdicts": verdicts,
            "parser_used": parser_used,
            "processing_time": max(0.0, time.time() - t0),
            "task_id": self.request.id,
        }
        
        # Update final progress - Сохранение результата
        update_processing_progress(self, 'save', 0.9, 'Сохраняю результат...')
        
        # Final completion
        update_processing_progress(self, 'complete', 1.0, 'Анализ завершен!')
        
        logger.info("PDF processing completed db_user_id=%s", db_user_id)
        return result

    except Exception as e:
        logger.error("PDF processing failed db_user_id=%s: %s", db_user_id, e)
        
        # Update error state
        self.update_state(
            state='FAILURE',
            meta={
                'error': str(e),
                'user_friendly_error': get_user_friendly_error(e, "PDF processing"),
                'file_path': file_path,
                "db_user_id": db_user_id,
                "telegram_chat_id": telegram_chat_id,
            }
        )
        
        # Retry if possible
        if self.request.retries < self.max_retries:
            logger.info(f"Retrying PDF processing (attempt {self.request.retries + 1})")
            raise self.retry(countdown=60)
        
        raise


@task(bind=True, max_retries=2, default_retry_delay=30)
def save_processing_result(self, result: Dict[str, Any]) -> bool:
    """
    Сохранение результатов обработки в базу данных
    
    Args:
        result: Результаты обработки PDF
        
    Returns:
        bool: True если сохранение успешно
    """
    try:
        from src.services.telegram_document_persist import save_telegram_processing_as_document

        doc_id = save_telegram_processing_as_document(result)
        if doc_id:
            result["document_id"] = doc_id
            redis_client = get_redis_client()
            if redis_client.is_healthy():
                redis_client.set(f"processing_result:{doc_id}", result, ttl=3600)
            return True
        logger.error("Failed to save Document for Telegram processing")
        return False
            
    except Exception as e:
        logger.error(f"Failed to save processing result: {e}")
        
        # Retry if possible
        if self.request.retries < self.max_retries:
            logger.info(f"Retrying save operation (attempt {self.request.retries + 1})")
            raise self.retry(countdown=30)
        
        return False


@task(bind=True)
def notify_user_completion(self, user_id: int, result: Dict[str, Any]) -> bool:
    """
    Уведомление пользователя о завершении обработки
    
    Args:
        user_id: ID пользователя
        result: Результаты обработки
        
    Returns:
        bool: True если уведомление отправлено
    """
    try:
        from src.bot import send_processing_result
        
        # Send result to user
        success = send_processing_result(user_id, result)
        
        if success:
            logger.info(f"Notification sent to user {user_id}")
        else:
            logger.warning(f"Failed to send notification to user {user_id}")
        
        return success
        
    except Exception as e:
        logger.error(f"Failed to notify user {user_id}: {e}")
        return False


@task(bind=True, max_retries=3)
def process_pdf_with_progress(
    self, file_path: str, db_user_id: int, company_id: int, telegram_chat_id: int
) -> Dict[str, Any]:
    """
    Полный процесс обработки PDF с прогрессом и уведомлениями.

    Args:
        file_path: Путь к PDF файлу
        db_user_id: users.id
        company_id: ID компании
        telegram_chat_id: Telegram user/chat id для уведомлений
    """
    try:
        result = process_pdf_async.delay(
            file_path, db_user_id, company_id, telegram_chat_id
        ).get()

        if not result.get("success", False):
            raise Exception("PDF processing failed")

        save_success = save_processing_result.delay(result).get()

        if not save_success:
            raise Exception("Failed to save processing result")

        notify_success = notify_user_completion.delay(telegram_chat_id, result).get()
        
        if not notify_success:
            logger.warning("Failed to notify user, but processing completed")
        
        return result
        
    except Exception as e:
        logger.error(f"Full PDF processing failed: {e}")
        raise


@task(bind=True)
def cleanup_processing_files(self, file_paths: list) -> int:
    """
    Очистка временных файлов обработки
    
    Args:
        file_paths: Список путей к файлам для удаления
        
    Returns:
        int: Количество удаленных файлов
    """
    deleted_count = 0
    
    for file_path in file_paths:
        try:
            if os.path.exists(file_path):
                os.remove(file_path)
                deleted_count += 1
                logger.debug(f"Deleted file: {file_path}")
        except Exception as e:
            logger.warning(f"Failed to delete file {file_path}: {e}")
    
    logger.info(f"Cleaned up {deleted_count} processing files")
    return deleted_count
