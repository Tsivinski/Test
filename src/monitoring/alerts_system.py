"""
Система алертов и уведомлений для мониторинга.
"""
import json
import time
from typing import Dict, List, Any, Optional
from datetime import datetime, timedelta
from dataclasses import dataclass
from enum import Enum

from src.utils.redis_client import get_redis_client
from src.monitoring.logging import get_logger

logger = get_logger(__name__)


class AlertLevel(Enum):
    """Уровни алертов."""
    INFO = "info"
    WARNING = "warning"
    ERROR = "error"
    CRITICAL = "critical"


@dataclass
class Alert:
    """Структура алерта."""
    id: str
    level: AlertLevel
    title: str
    message: str
    service: str
    timestamp: datetime
    resolved: bool = False
    resolved_at: Optional[datetime] = None
    metadata: Optional[Dict[str, Any]] = None


class AlertManager:
    """Менеджер алертов и уведомлений."""
    
    def __init__(self):
        self.redis_client = get_redis_client()
        self.alerts = {}
        self.thresholds = {
            'fallback_rate': 0.1,  # 10% fallback rate
            'queue_size': 100,     # 100 tasks in queue
            'response_time': 5.0,  # 5 seconds response time
            'error_rate': 0.05,    # 5% error rate
            'memory_usage': 0.8,   # 80% memory usage
            'cpu_usage': 0.8       # 80% CPU usage
        }
        self.stats = {
            'alerts_created': 0,
            'alerts_resolved': 0,
            'notifications_sent': 0
        }
    
    def create_alert(
        self, 
        level: AlertLevel, 
        title: str, 
        message: str, 
        service: str,
        metadata: Optional[Dict[str, Any]] = None
    ) -> Alert:
        """
        Создание нового алерта.
        
        Args:
            level: Уровень алерта
            title: Заголовок алерта
            message: Сообщение алерта
            service: Сервис, который вызвал алерт
            metadata: Дополнительные метаданные
            
        Returns:
            Созданный алерт
        """
        alert_id = f"{service}_{int(time.time())}"
        alert = Alert(
            id=alert_id,
            level=level,
            title=title,
            message=message,
            service=service,
            timestamp=datetime.now(),
            metadata=metadata or {}
        )
        
        self.alerts[alert_id] = alert
        self.stats['alerts_created'] += 1
        
        # Сохраняем в Redis
        if self.redis_client and self.redis_client.is_healthy():
            try:
                alert_data = {
                    'id': alert.id,
                    'level': alert.level.value,
                    'title': alert.title,
                    'message': alert.message,
                    'service': alert.service,
                    'timestamp': alert.timestamp.isoformat(),
                    'resolved': alert.resolved,
                    'resolved_at': alert.resolved_at.isoformat() if alert.resolved_at else None,
                    'metadata': alert.metadata
                }
                self.redis_client.setex(
                    f"alert:{alert_id}", 
                    86400,  # 24 hours
                    json.dumps(alert_data)
                )
            except Exception as e:
                logger.error(f"Failed to save alert to Redis: {e}")
        
        logger.warning(f"Alert created: {level.value.upper()} - {title}")
        return alert
    
    def resolve_alert(self, alert_id: str) -> bool:
        """
        Разрешение алерта.
        
        Args:
            alert_id: ID алерта
            
        Returns:
            True если алерт успешно разрешен
        """
        if alert_id in self.alerts:
            self.alerts[alert_id].resolved = True
            self.alerts[alert_id].resolved_at = datetime.now()
            self.stats['alerts_resolved'] += 1
            
            # Обновляем в Redis
            if self.redis_client and self.redis_client.is_healthy():
                try:
                    alert = self.alerts[alert_id]
                    alert_data = {
                        'id': alert.id,
                        'level': alert.level.value,
                        'title': alert.title,
                        'message': alert.message,
                        'service': alert.service,
                        'timestamp': alert.timestamp.isoformat(),
                        'resolved': alert.resolved,
                        'resolved_at': alert.resolved_at.isoformat(),
                        'metadata': alert.metadata
                    }
                    self.redis_client.setex(
                        f"alert:{alert_id}", 
                        86400,  # 24 hours
                        json.dumps(alert_data)
                    )
                except Exception as e:
                    logger.error(f"Failed to update alert in Redis: {e}")
            
            logger.info(f"Alert resolved: {alert_id}")
            return True
        
        return False
    
    def check_fallback_rate(self, current_rate: float) -> Optional[Alert]:
        """
        Проверка уровня fallback rate.
        
        Args:
            current_rate: Текущий уровень fallback rate
            
        Returns:
            Алерт если превышен порог
        """
        if current_rate > self.thresholds['fallback_rate']:
            return self.create_alert(
                level=AlertLevel.WARNING,
                title="High Fallback Rate",
                message=f"Fallback rate is {current_rate:.2%}, exceeding threshold of {self.thresholds['fallback_rate']:.2%}",
                service="ml_system",
                metadata={'fallback_rate': current_rate, 'threshold': self.thresholds['fallback_rate']}
            )
        return None
    
    def check_queue_size(self, queue_size: int) -> Optional[Alert]:
        """
        Проверка размера очереди задач.
        
        Args:
            queue_size: Текущий размер очереди
            
        Returns:
            Алерт если превышен порог
        """
        if queue_size > self.thresholds['queue_size']:
            return self.create_alert(
                level=AlertLevel.WARNING,
                title="Large Task Queue",
                message=f"Task queue size is {queue_size}, exceeding threshold of {self.thresholds['queue_size']}",
                service="celery",
                metadata={'queue_size': queue_size, 'threshold': self.thresholds['queue_size']}
            )
        return None
    
    def check_response_time(self, response_time: float) -> Optional[Alert]:
        """
        Проверка времени отклика.
        
        Args:
            response_time: Время отклика в секундах
            
        Returns:
            Алерт если превышен порог
        """
        if response_time > self.thresholds['response_time']:
            return self.create_alert(
                level=AlertLevel.WARNING,
                title="Slow Response Time",
                message=f"Response time is {response_time:.2f}s, exceeding threshold of {self.thresholds['response_time']}s",
                service="api",
                metadata={'response_time': response_time, 'threshold': self.thresholds['response_time']}
            )
        return None
    
    def check_error_rate(self, error_rate: float) -> Optional[Alert]:
        """
        Проверка уровня ошибок.
        
        Args:
            error_rate: Текущий уровень ошибок
            
        Returns:
            Алерт если превышен порог
        """
        if error_rate > self.thresholds['error_rate']:
            level = AlertLevel.CRITICAL if error_rate > 0.2 else AlertLevel.ERROR
            return self.create_alert(
                level=level,
                title="High Error Rate",
                message=f"Error rate is {error_rate:.2%}, exceeding threshold of {self.thresholds['error_rate']:.2%}",
                service="system",
                metadata={'error_rate': error_rate, 'threshold': self.thresholds['error_rate']}
            )
        return None
    
    def check_system_resources(self, memory_usage: float, cpu_usage: float) -> List[Alert]:
        """
        Проверка системных ресурсов.
        
        Args:
            memory_usage: Использование памяти (0.0-1.0)
            cpu_usage: Использование CPU (0.0-1.0)
            
        Returns:
            Список алертов
        """
        alerts = []
        
        if memory_usage > self.thresholds['memory_usage']:
            alerts.append(self.create_alert(
                level=AlertLevel.WARNING,
                title="High Memory Usage",
                message=f"Memory usage is {memory_usage:.1%}, exceeding threshold of {self.thresholds['memory_usage']:.1%}",
                service="system",
                metadata={'memory_usage': memory_usage, 'threshold': self.thresholds['memory_usage']}
            ))
        
        if cpu_usage > self.thresholds['cpu_usage']:
            alerts.append(self.create_alert(
                level=AlertLevel.WARNING,
                title="High CPU Usage",
                message=f"CPU usage is {cpu_usage:.1%}, exceeding threshold of {self.thresholds['cpu_usage']:.1%}",
                service="system",
                metadata={'cpu_usage': cpu_usage, 'threshold': self.thresholds['cpu_usage']}
            ))
        
        return alerts
    
    def get_active_alerts(self) -> List[Alert]:
        """Получение активных алертов."""
        return [alert for alert in self.alerts.values() if not alert.resolved]
    
    def get_alerts_by_service(self, service: str) -> List[Alert]:
        """Получение алертов по сервису."""
        return [alert for alert in self.alerts.values() if alert.service == service]
    
    def get_alerts_by_level(self, level: AlertLevel) -> List[Alert]:
        """Получение алертов по уровню."""
        return [alert for alert in self.alerts.values() if alert.level == level]
    
    def cleanup_old_alerts(self, days: int = 7) -> int:
        """
        Очистка старых алертов.
        
        Args:
            days: Количество дней для хранения алертов
            
        Returns:
            Количество удаленных алертов
        """
        cutoff_date = datetime.now() - timedelta(days=days)
        old_alerts = [
            alert_id for alert_id, alert in self.alerts.items()
            if alert.timestamp < cutoff_date
        ]
        
        for alert_id in old_alerts:
            del self.alerts[alert_id]
        
        logger.info(f"Cleaned up {len(old_alerts)} old alerts")
        return len(old_alerts)
    
    def get_stats(self) -> Dict[str, Any]:
        """Получение статистики алертов."""
        return {
            **self.stats,
            'active_alerts': len(self.get_active_alerts()),
            'total_alerts': len(self.alerts),
            'alerts_by_level': {
                level.value: len(self.get_alerts_by_level(level))
                for level in AlertLevel
            }
        }


# Глобальный экземпляр менеджера алертов
alert_manager = AlertManager()


def create_alert(
    level: AlertLevel, 
    title: str, 
    message: str, 
    service: str,
    metadata: Optional[Dict[str, Any]] = None
) -> Alert:
    """Удобная функция для создания алерта."""
    return alert_manager.create_alert(level, title, message, service, metadata)


def check_system_health() -> List[Alert]:
    """Проверка здоровья системы и создание алертов."""
    alerts = []
    
    try:
        # Проверяем fallback rate
        from src.ml.fallback_system import get_fallback_rate
        fallback_rate = get_fallback_rate()
        if fallback_rate > 0:
            alert = alert_manager.check_fallback_rate(fallback_rate)
            if alert:
                alerts.append(alert)
        
        # Проверяем размер очереди Celery
        from src.celery_app import celery_app
        try:
            inspect = celery_app.control.inspect()
            active_tasks = inspect.active()
            if active_tasks:
                total_tasks = sum(len(tasks) for tasks in active_tasks.values())
                alert = alert_manager.check_queue_size(total_tasks)
                if alert:
                    alerts.append(alert)
        except Exception as e:
            logger.warning(f"Failed to check Celery queue: {e}")
        
        # Проверяем системные ресурсы (упрощенная версия)
        import psutil
        memory_usage = psutil.virtual_memory().percent / 100
        cpu_usage = psutil.cpu_percent() / 100
        
        resource_alerts = alert_manager.check_system_resources(memory_usage, cpu_usage)
        alerts.extend(resource_alerts)
        
    except Exception as e:
        logger.error(f"Error checking system health: {e}")
        alerts.append(create_alert(
            AlertLevel.ERROR,
            "Health Check Failed",
            f"Failed to check system health: {str(e)}",
            "monitoring"
        ))
    
    return alerts
