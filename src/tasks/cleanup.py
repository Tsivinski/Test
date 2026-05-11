"""
Celery tasks for cleanup operations
"""

import os
import logging
import time
from datetime import datetime, timedelta
from typing import List, Dict, Any

from src.celery_app import task
from src.utils.redis_client import get_redis_client

logger = logging.getLogger(__name__)


@task(bind=True)
def cleanup_expired_tasks(self) -> Dict[str, Any]:
    """
    Очистка истекших задач из Redis
    
    Returns:
        Dict с результатами очистки
    """
    try:
        redis_client = get_redis_client()
        if not redis_client.is_healthy():
            logger.warning("Redis not available for cleanup")
            return {'success': False, 'reason': 'Redis not available'}
        
        # Clean up expired task results
        expired_keys = []
        current_time = time.time()
        
        # Find expired task result keys
        task_keys = redis_client.keys("celery-task-meta-*")
        for key in task_keys:
            try:
                ttl = redis_client.ttl(key)
                if ttl == -1:  # No expiration set
                    # Check if task is very old (older than 24 hours)
                    task_data = redis_client.get(key)
                    if task_data and isinstance(task_data, dict):
                        task_timestamp = task_data.get('timestamp', 0)
                        if current_time - task_timestamp > 86400:  # 24 hours
                            expired_keys.append(key)
                elif ttl == -2:  # Key doesn't exist
                    expired_keys.append(key)
            except Exception as e:
                logger.warning(f"Error checking key {key}: {e}")
                expired_keys.append(key)
        
        # Delete expired keys
        deleted_count = 0
        for key in expired_keys:
            if redis_client.delete(key):
                deleted_count += 1
        
        logger.info(f"Cleaned up {deleted_count} expired task results")
        return {
            'success': True,
            'deleted_count': deleted_count,
            'total_checked': len(task_keys)
        }
        
    except Exception as e:
        logger.error(f"Failed to cleanup expired tasks: {e}")
        return {'success': False, 'error': str(e)}


@task(bind=True)
def cleanup_old_files(self, days_old: int = 7) -> Dict[str, Any]:
    """
    Очистка старых файлов из директории uploads
    
    Args:
        days_old: Возраст файлов в днях для удаления
        
    Returns:
        Dict с результатами очистки
    """
    try:
        from src.config import UPLOADS_DIR
        
        if not os.path.exists(UPLOADS_DIR):
            logger.warning(f"Uploads directory not found: {UPLOADS_DIR}")
            return {'success': False, 'reason': 'Directory not found'}
        
        cutoff_time = time.time() - (days_old * 86400)  # days_old days in seconds
        deleted_files = []
        deleted_size = 0
        
        # Walk through uploads directory
        for root, dirs, files in os.walk(UPLOADS_DIR):
            for file in files:
                file_path = os.path.join(root, file)
                try:
                    # Check file age
                    file_mtime = os.path.getmtime(file_path)
                    if file_mtime < cutoff_time:
                        # Get file size before deletion
                        file_size = os.path.getsize(file_path)
                        
                        # Delete file
                        os.remove(file_path)
                        deleted_files.append(file_path)
                        deleted_size += file_size
                        
                        logger.debug(f"Deleted old file: {file_path}")
                        
                except Exception as e:
                    logger.warning(f"Failed to delete file {file_path}: {e}")
        
        logger.info(f"Cleaned up {len(deleted_files)} old files ({deleted_size / 1024 / 1024:.2f} MB)")
        return {
            'success': True,
            'deleted_files': len(deleted_files),
            'deleted_size_mb': deleted_size / 1024 / 1024,
            'files': deleted_files
        }
        
    except Exception as e:
        logger.error(f"Failed to cleanup old files: {e}")
        return {'success': False, 'error': str(e)}


@task(bind=True)
def cleanup_redis_cache(self, pattern: str = "*", max_age_hours: int = 24) -> Dict[str, Any]:
    """
    Очистка кэша Redis по паттерну и возрасту
    
    Args:
        pattern: Паттерн для поиска ключей
        max_age_hours: Максимальный возраст ключей в часах
        
    Returns:
        Dict с результатами очистки
    """
    try:
        redis_client = get_redis_client()
        if not redis_client.is_healthy():
            logger.warning("Redis not available for cache cleanup")
            return {'success': False, 'reason': 'Redis not available'}
        
        # Get keys matching pattern
        keys = redis_client.keys(pattern)
        if not keys:
            logger.info(f"No keys found matching pattern: {pattern}")
            return {'success': True, 'deleted_count': 0}
        
        # Check age and delete old keys
        current_time = time.time()
        max_age_seconds = max_age_hours * 3600
        deleted_count = 0
        
        for key in keys:
            try:
                # Check TTL
                ttl = redis_client.ttl(key)
                if ttl == -1:  # No expiration
                    # Check if key is old by trying to get its data
                    key_data = redis_client.get(key)
                    if key_data and isinstance(key_data, dict):
                        key_timestamp = key_data.get('timestamp', 0)
                        if current_time - key_timestamp > max_age_seconds:
                            if redis_client.delete(key):
                                deleted_count += 1
                elif ttl == -2:  # Key doesn't exist
                    deleted_count += 1
                    
            except Exception as e:
                logger.warning(f"Error checking key {key}: {e}")
        
        logger.info(f"Cleaned up {deleted_count} cache entries matching pattern {pattern}")
        return {
            'success': True,
            'deleted_count': deleted_count,
            'total_checked': len(keys),
            'pattern': pattern
        }
        
    except Exception as e:
        logger.error(f"Failed to cleanup Redis cache: {e}")
        return {'success': False, 'error': str(e)}


@task(bind=True)
def cleanup_processing_results(self, hours_old: int = 24) -> Dict[str, Any]:
    """
    Очистка результатов обработки из Redis
    
    Args:
        hours_old: Возраст результатов в часах для удаления
        
    Returns:
        Dict с результатами очистки
    """
    try:
        redis_client = get_redis_client()
        if not redis_client.is_healthy():
            logger.warning("Redis not available for results cleanup")
            return {'success': False, 'reason': 'Redis not available'}
        
        # Find processing result keys
        result_keys = redis_client.keys("processing_result:*")
        ml_keys = redis_client.keys("ml_prediction:*")
        
        all_keys = result_keys + ml_keys
        deleted_count = 0
        current_time = time.time()
        max_age_seconds = hours_old * 3600
        
        for key in all_keys:
            try:
                # Check if key is old
                key_data = redis_client.get(key)
                if key_data and isinstance(key_data, dict):
                    key_timestamp = key_data.get('processing_time', 0)
                    if current_time - key_timestamp > max_age_seconds:
                        if redis_client.delete(key):
                            deleted_count += 1
                            
            except Exception as e:
                logger.warning(f"Error checking key {key}: {e}")
        
        logger.info(f"Cleaned up {deleted_count} processing results")
        return {
            'success': True,
            'deleted_count': deleted_count,
            'total_checked': len(all_keys)
        }
        
    except Exception as e:
        logger.error(f"Failed to cleanup processing results: {e}")
        return {'success': False, 'error': str(e)}


@task(bind=True)
def full_cleanup(self) -> Dict[str, Any]:
    """
    Полная очистка системы
    
    Returns:
        Dict с результатами очистки
    """
    try:
        results = {}
        
        # Clean up expired tasks
        task_cleanup = cleanup_expired_tasks.delay().get()
        results['tasks'] = task_cleanup
        
        # Clean up old files
        file_cleanup = cleanup_old_files.delay(days_old=7).get()
        results['files'] = file_cleanup
        
        # Clean up Redis cache
        cache_cleanup = cleanup_redis_cache.delay(max_age_hours=24).get()
        results['cache'] = cache_cleanup
        
        # Clean up processing results
        results_cleanup = cleanup_processing_results.delay(hours_old=24).get()
        results['results'] = results_cleanup
        
        logger.info("Full cleanup completed")
        return {
            'success': True,
            'results': results,
            'timestamp': datetime.now().isoformat()
        }
        
    except Exception as e:
        logger.error(f"Full cleanup failed: {e}")
        return {'success': False, 'error': str(e)}
