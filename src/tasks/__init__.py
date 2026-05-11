"""
Celery tasks package
"""

# Import all task modules to register them (with Celery optional)
try:
    from . import pdf_processing
    from . import ml_tasks
    from . import notifications
    from . import cleanup
    from . import monitoring
    from . import folder_monitor
    __all__ = ['pdf_processing', 'ml_tasks', 'notifications', 'cleanup', 'monitoring', 'folder_monitor']
except ImportError:
    # Celery not installed, tasks not available
    __all__ = []

