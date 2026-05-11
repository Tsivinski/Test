"""
Celery tasks for monitoring and health checks
"""

import logging
import time
from typing import Dict, Any, Optional

from src.celery_app import task
from src.utils.redis_client import get_redis_client

logger = logging.getLogger(__name__)


@task(bind=True)
def health_check(self) -> Dict[str, Any]:
    """
    Проверка здоровья системы
    
    Returns:
        Dict с результатами проверки здоровья
    """
    try:
        health_status = {
            'timestamp': time.time(),
            'overall_status': 'healthy',
            'components': {}
        }
        
        # Check Redis
        try:
            redis_client = get_redis_client()
            if redis_client.is_healthy():
                redis_info = redis_client.info()
                health_status['components']['redis'] = {
                    'status': 'healthy',
                    'connected_clients': redis_info.get('connected_clients', 0),
                    'used_memory': redis_info.get('used_memory_human', 'unknown'),
                    'uptime': redis_info.get('uptime_in_seconds', 0)
                }
            else:
                health_status['components']['redis'] = {
                    'status': 'unhealthy',
                    'error': 'Connection failed'
                }
                health_status['overall_status'] = 'degraded'
        except Exception as e:
            health_status['components']['redis'] = {
                'status': 'unhealthy',
                'error': str(e)
            }
            health_status['overall_status'] = 'degraded'
        
        # Check database
        try:
            from src.db import get_db_connection
            conn = get_db_connection()
            if conn:
                cursor = conn.cursor()
                cursor.execute("SELECT 1")
                cursor.fetchone()
                conn.close()
                
                health_status['components']['database'] = {
                    'status': 'healthy',
                    'connection': 'successful'
                }
            else:
                health_status['components']['database'] = {
                    'status': 'unhealthy',
                    'error': 'No connection'
                }
                health_status['overall_status'] = 'degraded'
        except Exception as e:
            health_status['components']['database'] = {
                'status': 'unhealthy',
                'error': str(e)
            }
            health_status['overall_status'] = 'degraded'
        
        # Check ML models
        try:
            from src.ml.enhanced_ai_analyzer import EnhancedAIAnalyzer
            analyzer = EnhancedAIAnalyzer()
            # Try to load model (this will fail if model is corrupted)
            model_loaded = analyzer.model is not None
            
            health_status['components']['ml_models'] = {
                'status': 'healthy' if model_loaded else 'degraded',
                'enhanced_model': 'loaded' if model_loaded else 'not_loaded'
            }
            
            if not model_loaded:
                health_status['overall_status'] = 'degraded'
                
        except Exception as e:
            health_status['components']['ml_models'] = {
                'status': 'unhealthy',
                'error': str(e)
            }
            health_status['overall_status'] = 'degraded'
        
        # Check file system
        try:
            from src.config import UPLOADS_DIR
            import os
            
            if os.path.exists(UPLOADS_DIR) and os.access(UPLOADS_DIR, os.W_OK):
                health_status['components']['filesystem'] = {
                    'status': 'healthy',
                    'uploads_dir': 'accessible'
                }
            else:
                health_status['components']['filesystem'] = {
                    'status': 'unhealthy',
                    'error': 'Uploads directory not accessible'
                }
                health_status['overall_status'] = 'degraded'
        except Exception as e:
            health_status['components']['filesystem'] = {
                'status': 'unhealthy',
                'error': str(e)
            }
            health_status['overall_status'] = 'degraded'
        
        logger.info(f"Health check completed: {health_status['overall_status']}")
        return health_status
        
    except Exception as e:
        logger.error(f"Health check failed: {e}")
        return {
            'timestamp': time.time(),
            'overall_status': 'unhealthy',
            'error': str(e)
        }


@task(bind=True)
def check_system_metrics(self) -> Dict[str, Any]:
    """
    Сбор метрик системы
    
    Returns:
        Dict с метриками системы
    """
    try:
        metrics = {
            'timestamp': time.time(),
            'system': {},
            'application': {},
            'database': {},
            'redis': {}
        }
        
        # System metrics
        try:
            import psutil
            
            metrics['system'] = {
                'cpu_percent': psutil.cpu_percent(interval=1),
                'memory_percent': psutil.virtual_memory().percent,
                'disk_percent': psutil.disk_usage('/').percent,
                'load_average': psutil.getloadavg() if hasattr(psutil, 'getloadavg') else None
            }
        except ImportError:
            metrics['system'] = {'error': 'psutil not available'}
        except Exception as e:
            metrics['system'] = {'error': str(e)}
        
        # Application metrics
        try:
            from src.monitoring.metrics_system import metrics_collector
            
            app_metrics = metrics_collector.get_metrics()
            metrics['application'] = app_metrics
        except Exception as e:
            metrics['application'] = {'error': str(e)}
        
        # Database metrics
        try:
            from src.db import get_db_connection
            conn = get_db_connection()
            if conn:
                cursor = conn.cursor()
                
                # Get table sizes
                cursor.execute("""
                    SELECT name, COUNT(*) as count 
                    FROM sqlite_master 
                    WHERE type='table' 
                    GROUP BY name
                """)
                table_counts = dict(cursor.fetchall())
                
                metrics['database'] = {
                    'table_counts': table_counts,
                    'total_tables': len(table_counts)
                }
                
                conn.close()
        except Exception as e:
            metrics['database'] = {'error': str(e)}
        
        # Redis metrics
        try:
            redis_client = get_redis_client()
            if redis_client.is_healthy():
                redis_info = redis_client.info()
                metrics['redis'] = {
                    'connected_clients': redis_info.get('connected_clients', 0),
                    'used_memory': redis_info.get('used_memory', 0),
                    'used_memory_human': redis_info.get('used_memory_human', 'unknown'),
                    'keyspace_hits': redis_info.get('keyspace_hits', 0),
                    'keyspace_misses': redis_info.get('keyspace_misses', 0),
                    'uptime': redis_info.get('uptime_in_seconds', 0)
                }
        except Exception as e:
            metrics['redis'] = {'error': str(e)}
        
        logger.info("System metrics collected")
        return metrics
        
    except Exception as e:
        logger.error(f"Failed to collect system metrics: {e}")
        return {
            'timestamp': time.time(),
            'error': str(e)
        }


@task(bind=True)
def check_task_queue_health(self) -> Dict[str, Any]:
    """
    Проверка здоровья очереди задач
    
    Returns:
        Dict с результатами проверки очереди
    """
    try:
        from celery import current_app
        
        # Get queue information
        inspect = current_app.control.inspect()
        
        # Get active tasks
        active_tasks = inspect.active()
        
        # Get scheduled tasks
        scheduled_tasks = inspect.scheduled()
        
        # Get reserved tasks
        reserved_tasks = inspect.reserved()
        
        queue_health = {
            'timestamp': time.time(),
            'status': 'healthy',
            'queues': {},
            'workers': {},
            'tasks': {
                'active': 0,
                'scheduled': 0,
                'reserved': 0
            }
        }
        
        # Count tasks
        if active_tasks:
            for worker, tasks in active_tasks.items():
                queue_health['tasks']['active'] += len(tasks)
                queue_health['workers'][worker] = {
                    'active_tasks': len(tasks),
                    'status': 'healthy'
                }
        
        if scheduled_tasks:
            for worker, tasks in scheduled_tasks.items():
                queue_health['tasks']['scheduled'] += len(tasks)
        
        if reserved_tasks:
            for worker, tasks in reserved_tasks.items():
                queue_health['tasks']['reserved'] += len(tasks)
        
        # Check for stuck tasks
        total_tasks = (queue_health['tasks']['active'] + 
                      queue_health['tasks']['scheduled'] + 
                      queue_health['tasks']['reserved'])
        
        if total_tasks > 100:  # Threshold for too many tasks
            queue_health['status'] = 'degraded'
            queue_health['warning'] = f'High task count: {total_tasks}'
        
        logger.info(f"Task queue health check: {queue_health['status']}")
        return queue_health
        
    except Exception as e:
        logger.error(f"Task queue health check failed: {e}")
        return {
            'timestamp': time.time(),
            'status': 'unhealthy',
            'error': str(e)
        }


@task(bind=True)
def send_health_report(self) -> bool:
    """
    Отправка отчета о здоровье системы
    
    Returns:
        bool: True если отчет отправлен
    """
    try:
        # Get health status
        health_status = health_check.delay().get()
        
        # Get system metrics
        metrics = check_system_metrics.delay().get()
        
        # Get queue health
        queue_health = check_task_queue_health.delay().get()
        
        # Format report
        overall_status = health_status.get('overall_status', 'unknown')
        
        if overall_status == 'healthy':
            emoji = '✅'
            status_text = 'Система работает нормально'
        elif overall_status == 'degraded':
            emoji = '⚠️'
            status_text = 'Система работает с ограничениями'
        else:
            emoji = '❌'
            status_text = 'Проблемы с системой'
        
        # Create report message
        report_message = f"""
{emoji} <b>Отчет о здоровье системы</b>

📊 <b>Общий статус:</b> {status_text}
🕐 <b>Время проверки:</b> {time.strftime('%Y-%m-%d %H:%M:%S')}

<b>Компоненты:</b>
        """.strip()
        
        # Add component status
        components = health_status.get('components', {})
        for component, status in components.items():
            comp_emoji = '✅' if status.get('status') == 'healthy' else '❌'
            report_message += f"\n{comp_emoji} {component}: {status.get('status', 'unknown')}"
        
        # Add system metrics if available
        system_metrics = metrics.get('system', {})
        if 'cpu_percent' in system_metrics:
            report_message += f"""

<b>Метрики системы:</b>
🖥️ CPU: {system_metrics.get('cpu_percent', 0):.1f}%
💾 Память: {system_metrics.get('memory_percent', 0):.1f}%
💿 Диск: {system_metrics.get('disk_percent', 0):.1f}%
            """.strip()
        
        # Send to admin
        from src.tasks.notifications import send_admin_alert
        return send_admin_alert.delay(
            'health_report',
            report_message,
            {
                'overall_status': overall_status,
                'components_checked': len(components),
                'timestamp': health_status.get('timestamp')
            }
        ).get()
        
    except Exception as e:
        logger.error(f"Failed to send health report: {e}")
        return False
