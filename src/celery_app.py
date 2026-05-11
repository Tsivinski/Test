"""
Celery application configuration
"""

import os
import logging
from celery import Celery
from celery.signals import worker_ready, worker_shutdown
from kombu import Queue

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Import beat schedule
try:
    from src.celery_beat_schedule import get_beat_schedule
    BEAT_AVAILABLE = True
except ImportError:
    BEAT_AVAILABLE = False
    get_beat_schedule = lambda: {}

# Celery configuration
# Use REDIS_HOST from config for local development, fallback to localhost
from src.config import REDIS_HOST, REDIS_PORT
redis_host = REDIS_HOST if REDIS_HOST != 'redis' else 'localhost'  # Fix Docker hostname for local dev
CELERY_BROKER_URL = os.getenv('CELERY_BROKER_URL', f'redis://{redis_host}:{REDIS_PORT}/0')
CELERY_RESULT_BACKEND = os.getenv('CELERY_RESULT_BACKEND', f'redis://{redis_host}:{REDIS_PORT}/0')

# Create Celery app
app = Celery('pdf_check_bot')

# Celery configuration
app.conf.update(
    broker_url=CELERY_BROKER_URL,
    result_backend=CELERY_RESULT_BACKEND,
    task_serializer='json',
    accept_content=['json'],
    result_serializer='json',
    timezone='UTC',
    enable_utc=True,
    
    # Task routing
    task_routes={
        'src.tasks.pdf_processing.*': {'queue': 'pdf_processing'},
        'src.tasks.ml_tasks.*': {'queue': 'ml_processing'},
        'src.tasks.notifications.*': {'queue': 'notifications'},
    },
    
    # Queue configuration
    task_default_queue='default',
    task_queues=(
        Queue('default', routing_key='default'),
        Queue('pdf_processing', routing_key='pdf_processing'),
        Queue('ml_processing', routing_key='ml_processing'),
        Queue('notifications', routing_key='notifications'),
    ),
    
    # Task execution settings
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    task_reject_on_worker_lost=True,
    
    # Retry settings
    task_default_retry_delay=60,
    task_max_retries=3,
    
    # Result settings
    result_expires=3600,  # 1 hour
    result_persistent=True,
    
    # Monitoring
    worker_send_task_events=True,
    task_send_sent_event=True,
    
    # Beat schedule for periodic tasks
    beat_schedule=get_beat_schedule() if BEAT_AVAILABLE else {
        'cleanup-expired-tasks': {
            'task': 'src.tasks.cleanup.cleanup_expired_tasks',
            'schedule': 3600.0,  # Every hour
        },
        'health-check': {
            'task': 'src.tasks.monitoring.health_check',
            'schedule': 300.0,  # Every 5 minutes
        },
        'monitor-uploads-folder': {
            'task': 'src.tasks.folder_monitor.monitor_uploads_folder',
            'schedule': 60.0,  # Every minute
        },
    },
)

# Worker signals
@worker_ready.connect
def worker_ready_handler(sender=None, **kwargs):
    """Called when worker is ready"""
    logger.info("Celery worker is ready")

@worker_shutdown.connect
def worker_shutdown_handler(sender=None, **kwargs):
    """Called when worker is shutting down"""
    logger.info("Celery worker is shutting down")

# Task decorators
def task(*args, **kwargs):
    """Custom task decorator with default settings"""
    kwargs.setdefault('bind', True)
    kwargs.setdefault('autoretry_for', (Exception,))
    kwargs.setdefault('retry_kwargs', {'max_retries': 3, 'countdown': 60})
    return app.task(*args, **kwargs)

# Import tasks to register them (folder_monitor — legacy SQLite; без него воркер всё равно обрабатывает PDF/уведомления)
from src.tasks import pdf_processing, ml_tasks, notifications, cleanup, monitoring

try:
    from src.tasks import folder_monitor  # noqa: F401
except ImportError as e:
    logger.warning("Celery: задачи folder_monitor не зарегистрированы (%s)", e)

if __name__ == '__main__':
    app.start()
