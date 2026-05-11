"""
Celery Beat schedule configuration for periodic tasks
"""

from celery.schedules import crontab

# Celery Beat schedule
beat_schedule = {
    # Cleanup old files daily at 2 AM
    'cleanup-old-files': {
        'task': 'src.tasks.cleanup.cleanup_old_files_task',
        'schedule': crontab(hour=2, minute=0),
        'args': (30,),  # Delete files older than 30 days
    },
    
    # Aggregate statistics every hour
    'aggregate-statistics': {
        'task': 'src.tasks.monitoring.aggregate_statistics_task',
        'schedule': crontab(minute=0),  # Every hour
    },
    
    # Model monitoring every 15 minutes
    'monitor-models': {
        'task': 'src.tasks.monitoring.monitor_models_task',
        'schedule': crontab(minute='*/15'),  # Every 15 minutes
    },
    
    # Health checks every 5 minutes
    'health-check': {
        'task': 'src.tasks.monitoring.health_check_task',
        'schedule': crontab(minute='*/5'),  # Every 5 minutes
    },
    
    # Check for documents to auto-process (every minute)
    'auto-process-documents': {
        'task': 'src.tasks.pdf_processing.auto_process_pending_documents',
        'schedule': crontab(minute='*/1'),  # Every minute
    },
    
    # Cleanup temporary files every hour
    'cleanup-temp-files': {
        'task': 'src.tasks.cleanup.cleanup_temp_files_task',
        'schedule': crontab(minute=30),  # Every hour at :30
    },
}


def get_beat_schedule():
    """Get the Celery Beat schedule configuration."""
    return beat_schedule

