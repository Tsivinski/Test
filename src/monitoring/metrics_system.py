# metrics_system.py - Система метрик и алертов
import json
import logging
import smtplib
import threading
import time
from collections import defaultdict, deque
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta
from email.mime.multipart import MimeMultipart
from email.mime.text import MimeText
from enum import Enum
from typing import Any, Callable, Dict, List, Optional

import requests

logger = logging.getLogger(__name__)


class MetricType(Enum):
    COUNTER = "counter"
    GAUGE = "gauge"
    HISTOGRAM = "histogram"
    TIMER = "timer"


class AlertSeverity(Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


@dataclass
class Metric:
    """Метрика"""

    name: str
    value: float
    timestamp: datetime
    labels: Dict[str, str] = None
    metric_type: MetricType = MetricType.GAUGE

    def __post_init__(self):
        if self.labels is None:
            self.labels = {}


@dataclass
class AlertRule:
    """Правило алерта"""

    name: str
    metric_name: str
    condition: str  # ">", "<", "==", "!=", ">=", "<="
    threshold: float
    severity: AlertSeverity
    description: str
    is_enabled: bool = True
    cooldown_minutes: int = 5


@dataclass
class Alert:
    """Алерт"""

    rule_name: str
    metric_name: str
    current_value: float
    threshold: float
    severity: AlertSeverity
    message: str
    timestamp: datetime
    is_resolved: bool = False


class MetricsCollector:
    """Сборщик метрик"""

    def __init__(self, max_metrics: int = 10000):
        self.metrics: Dict[str, deque] = defaultdict(lambda: deque(maxlen=max_metrics))
        self.counters: Dict[str, float] = defaultdict(float)
        self.gauges: Dict[str, float] = defaultdict(float)
        self.histograms: Dict[str, List[float]] = defaultdict(list)
        self.timers: Dict[str, List[float]] = defaultdict(list)
        self.lock = threading.RLock()

    def increment_counter(
        self, name: str, value: float = 1.0, labels: Dict[str, str] = None
    ):
        """Увеличивает счетчик"""
        with self.lock:
            self.counters[name] += value
            self._record_metric(name, self.counters[name], MetricType.COUNTER, labels)

    def set_gauge(self, name: str, value: float, labels: Dict[str, str] = None):
        """Устанавливает значение датчика"""
        with self.lock:
            self.gauges[name] = value
            self._record_metric(name, value, MetricType.GAUGE, labels)

    def record_histogram(self, name: str, value: float, labels: Dict[str, str] = None):
        """Записывает значение в гистограмму"""
        with self.lock:
            self.histograms[name].append(value)
            # Ограничиваем размер гистограммы
            if len(self.histograms[name]) > 1000:
                self.histograms[name] = self.histograms[name][-1000:]
            self._record_metric(name, value, MetricType.HISTOGRAM, labels)

    def record_timer(
        self, name: str, duration_seconds: float, labels: Dict[str, str] = None
    ):
        """Записывает время выполнения"""
        with self.lock:
            self.timers[name].append(duration_seconds)
            # Ограничиваем размер таймера
            if len(self.timers[name]) > 1000:
                self.timers[name] = self.timers[name][-1000:]
            self._record_metric(name, duration_seconds, MetricType.TIMER, labels)

    def _record_metric(
        self,
        name: str,
        value: float,
        metric_type: MetricType,
        labels: Dict[str, str] = None,
    ):
        """Записывает метрику"""
        metric = Metric(
            name=name,
            value=value,
            timestamp=datetime.now(),
            labels=labels or {},
            metric_type=metric_type,
        )

        self.metrics[name].append(metric)

    def get_metric_value(
        self, name: str, metric_type: MetricType = None
    ) -> Optional[float]:
        """Получает текущее значение метрики"""
        with self.lock:
            if metric_type == MetricType.COUNTER or name in self.counters:
                return self.counters.get(name, 0.0)
            elif metric_type == MetricType.GAUGE or name in self.gauges:
                return self.gauges.get(name, 0.0)
            elif metric_type == MetricType.HISTOGRAM and name in self.histograms:
                values = self.histograms[name]
                return sum(values) / len(values) if values else 0.0
            elif metric_type == MetricType.TIMER and name in self.timers:
                values = self.timers[name]
                return sum(values) / len(values) if values else 0.0
            else:
                # Возвращаем последнее значение
                if name in self.metrics and self.metrics[name]:
                    return self.metrics[name][-1].value
                return None

    def get_metric_stats(self, name: str) -> Dict[str, Any]:
        """Получает статистику метрики"""
        with self.lock:
            if name not in self.metrics:
                return {}

            values = [m.value for m in self.metrics[name]]
            if not values:
                return {}

            return {
                "count": len(values),
                "min": min(values),
                "max": max(values),
                "avg": sum(values) / len(values),
                "latest": values[-1],
                "latest_timestamp": self.metrics[name][-1].timestamp.isoformat(),
            }

    def get_all_metrics(self) -> Dict[str, Any]:
        """Получает все метрики"""
        with self.lock:
            all_metrics = {}

            # Счетчики
            for name, value in self.counters.items():
                all_metrics[f"counter.{name}"] = value

            # Датчики
            for name, value in self.gauges.items():
                all_metrics[f"gauge.{name}"] = value

            # Гистограммы
            for name, values in self.histograms.items():
                if values:
                    all_metrics[f"histogram.{name}.avg"] = sum(values) / len(values)
                    all_metrics[f"histogram.{name}.min"] = min(values)
                    all_metrics[f"histogram.{name}.max"] = max(values)
                    all_metrics[f"histogram.{name}.count"] = len(values)

            # Таймеры
            for name, values in self.timers.items():
                if values:
                    all_metrics[f"timer.{name}.avg"] = sum(values) / len(values)
                    all_metrics[f"timer.{name}.min"] = min(values)
                    all_metrics[f"timer.{name}.max"] = max(values)
                    all_metrics[f"timer.{name}.count"] = len(values)

            return all_metrics


class AlertManager:
    """Менеджер алертов"""

    def __init__(self):
        self.rules: List[AlertRule] = []
        self.active_alerts: Dict[str, Alert] = {}
        self.alert_history: List[Alert] = []
        self.last_alert_time: Dict[str, datetime] = {}
        self.notification_channels = []
        self.lock = threading.RLock()

    def add_rule(self, rule: AlertRule):
        """Добавляет правило алерта"""
        with self.lock:
            self.rules.append(rule)
            logger.info(f"Added alert rule: {rule.name}")

    def check_alerts(self, metrics_collector: MetricsCollector):
        """Проверяет алерты на основе метрик"""
        with self.lock:
            for rule in self.rules:
                if not rule.is_enabled:
                    continue

                current_value = metrics_collector.get_metric_value(rule.metric_name)
                if current_value is None:
                    continue

                # Проверяем условие
                should_alert = self._evaluate_condition(
                    current_value, rule.condition, rule.threshold
                )

                if should_alert:
                    # Проверяем cooldown
                    last_alert = self.last_alert_time.get(rule.name)
                    if last_alert and datetime.now() - last_alert < timedelta(
                        minutes=rule.cooldown_minutes
                    ):
                        continue

                    # Создаем алерт
                    alert = Alert(
                        rule_name=rule.name,
                        metric_name=rule.metric_name,
                        current_value=current_value,
                        threshold=rule.threshold,
                        severity=rule.severity,
                        message=f"{rule.description}: {rule.metric_name} = {current_value} {rule.condition} {rule.threshold}",
                        timestamp=datetime.now(),
                    )

                    self.active_alerts[rule.name] = alert
                    self.alert_history.append(alert)
                    self.last_alert_time[rule.name] = datetime.now()

                    # Отправляем уведомления
                    self._send_notifications(alert)

                    logger.warning(f"Alert triggered: {alert.message}")

    def _evaluate_condition(
        self, value: float, condition: str, threshold: float
    ) -> bool:
        """Оценивает условие алерта"""
        if condition == ">":
            return value > threshold
        elif condition == "<":
            return value < threshold
        elif condition == "==":
            return abs(value - threshold) < 0.001
        elif condition == "!=":
            return abs(value - threshold) >= 0.001
        elif condition == ">=":
            return value >= threshold
        elif condition == "<=":
            return value <= threshold
        else:
            return False

    def resolve_alert(self, rule_name: str):
        """Разрешает алерт"""
        with self.lock:
            if rule_name in self.active_alerts:
                alert = self.active_alerts[rule_name]
                alert.is_resolved = True
                del self.active_alerts[rule_name]
                logger.info(f"Alert resolved: {rule_name}")

    def _send_notifications(self, alert: Alert):
        """Отправляет уведомления"""
        for channel in self.notification_channels:
            try:
                channel.send_alert(alert)
            except Exception as e:
                logger.error(
                    f"Error sending notification via {channel.__class__.__name__}: {e}"
                )

    def add_notification_channel(self, channel):
        """Добавляет канал уведомлений"""
        self.notification_channels.append(channel)

    def get_active_alerts(self) -> List[Alert]:
        """Получает активные алерты"""
        with self.lock:
            return list(self.active_alerts.values())

    def get_alert_history(self, hours: int = 24) -> List[Alert]:
        """Получает историю алертов"""
        cutoff_time = datetime.now() - timedelta(hours=hours)
        return [alert for alert in self.alert_history if alert.timestamp >= cutoff_time]


class EmailNotificationChannel:
    """Канал уведомлений по email"""

    def __init__(
        self,
        smtp_server: str,
        smtp_port: int,
        username: str,
        password: str,
        from_email: str,
        to_emails: List[str],
    ):
        self.smtp_server = smtp_server
        self.smtp_port = smtp_port
        self.username = username
        self.password = password
        self.from_email = from_email
        self.to_emails = to_emails

    def send_alert(self, alert: Alert):
        """Отправляет алерт по email"""
        try:
            msg = MimeMultipart()
            msg["From"] = self.from_email
            msg["To"] = ", ".join(self.to_emails)
            msg["Subject"] = f"ALERT [{alert.severity.value.upper()}] {alert.rule_name}"

            body = f"""
            Alert Details:
            Rule: {alert.rule_name}
            Metric: {alert.metric_name}
            Current Value: {alert.current_value}
            Threshold: {alert.threshold}
            Severity: {alert.severity.value}
            Message: {alert.message}
            Timestamp: {alert.timestamp.isoformat()}
            """

            msg.attach(MimeText(body, "plain"))

            with smtplib.SMTP(self.smtp_server, self.smtp_port) as server:
                server.starttls()
                server.login(self.username, self.password)
                server.send_message(msg)

            logger.info(f"Alert email sent for {alert.rule_name}")

        except Exception as e:
            logger.error(f"Error sending email alert: {e}")


class SlackNotificationChannel:
    """Канал уведомлений в Slack"""

    def __init__(self, webhook_url: str, channel: str = "#alerts"):
        self.webhook_url = webhook_url
        self.channel = channel

    def send_alert(self, alert: Alert):
        """Отправляет алерт в Slack"""
        try:
            color_map = {
                AlertSeverity.LOW: "#36a64f",
                AlertSeverity.MEDIUM: "#ffeb3b",
                AlertSeverity.HIGH: "#ff9800",
                AlertSeverity.CRITICAL: "#f44336",
            }

            payload = {
                "channel": self.channel,
                "attachments": [
                    {
                        "color": color_map.get(alert.severity, "#36a64f"),
                        "title": f"Alert: {alert.rule_name}",
                        "text": alert.message,
                        "fields": [
                            {
                                "title": "Metric",
                                "value": alert.metric_name,
                                "short": True,
                            },
                            {
                                "title": "Current Value",
                                "value": str(alert.current_value),
                                "short": True,
                            },
                            {
                                "title": "Threshold",
                                "value": str(alert.threshold),
                                "short": True,
                            },
                            {
                                "title": "Severity",
                                "value": alert.severity.value,
                                "short": True,
                            },
                        ],
                        "timestamp": int(alert.timestamp.timestamp()),
                    }
                ],
            }

            response = requests.post(self.webhook_url, json=payload)
            response.raise_for_status()

            logger.info(f"Alert sent to Slack for {alert.rule_name}")

        except Exception as e:
            logger.error(f"Error sending Slack alert: {e}")


class MetricsDashboard:
    """Дашборд метрик"""

    def __init__(
        self, metrics_collector: MetricsCollector, alert_manager: AlertManager
    ):
        self.metrics_collector = metrics_collector
        self.alert_manager = alert_manager

    def get_dashboard_data(self) -> Dict[str, Any]:
        """Получает данные для дашборда"""
        return {
            "timestamp": datetime.now().isoformat(),
            "metrics": self.metrics_collector.get_all_metrics(),
            "active_alerts": [
                asdict(alert) for alert in self.alert_manager.get_active_alerts()
            ],
            "alert_history_24h": len(self.alert_manager.get_alert_history(24)),
            "system_health": self._calculate_system_health(),
        }

    def _calculate_system_health(self) -> str:
        """Вычисляет общее состояние системы"""
        active_alerts = self.alert_manager.get_active_alerts()

        if not active_alerts:
            return "healthy"

        critical_alerts = [
            a for a in active_alerts if a.severity == AlertSeverity.CRITICAL
        ]
        if critical_alerts:
            return "critical"

        high_alerts = [a for a in active_alerts if a.severity == AlertSeverity.HIGH]
        if high_alerts:
            return "warning"

        return "degraded"


# Глобальные экземпляры
metrics_collector = MetricsCollector()
alert_manager = AlertManager()
dashboard = MetricsDashboard(metrics_collector, alert_manager)


# Декораторы для автоматического сбора метрик
def track_metric(metric_name: str, metric_type: MetricType = MetricType.TIMER):
    """Декоратор для отслеживания метрик"""

    def decorator(func):
        def wrapper(*args, **kwargs):
            start_time = time.time()

            try:
                result = func(*args, **kwargs)

                # Записываем успешное выполнение
                duration = time.time() - start_time
                if metric_type == MetricType.TIMER:
                    metrics_collector.record_timer(metric_name, duration)
                else:
                    metrics_collector.set_gauge(metric_name, duration)

                return result

            except Exception as e:
                # Записываем ошибку
                metrics_collector.increment_counter(f"{metric_name}.errors")
                raise e

        return wrapper

    return decorator


def track_api_call(endpoint: str):
    """Декоратор для отслеживания API вызовов"""

    def decorator(func):
        def wrapper(*args, **kwargs):
            start_time = time.time()

            try:
                result = func(*args, **kwargs)

                # Записываем успешный вызов
                duration = time.time() - start_time
                metrics_collector.increment_counter(f"api.{endpoint}.success")
                metrics_collector.record_timer(f"api.{endpoint}.duration", duration)

                return result

            except Exception as e:
                # Записываем ошибку
                duration = time.time() - start_time
                metrics_collector.increment_counter(f"api.{endpoint}.errors")
                metrics_collector.record_timer(
                    f"api.{endpoint}.error_duration", duration
                )
                raise e

        return wrapper

    return decorator


# Функции для интеграции с существующим кодом
def setup_default_alerts():
    """Настраивает стандартные алерты"""

    # Алерты для производительности
    alert_manager.add_rule(
        AlertRule(
            name="high_response_time",
            metric_name="api.checks.duration",
            condition=">",
            threshold=5.0,
            severity=AlertSeverity.HIGH,
            description="Высокое время ответа API",
            cooldown_minutes=10,
        )
    )

    # Алерты для ошибок
    alert_manager.add_rule(
        AlertRule(
            name="high_error_rate",
            metric_name="api.checks.errors",
            condition=">",
            threshold=10.0,
            severity=AlertSeverity.MEDIUM,
            description="Высокий уровень ошибок API",
            cooldown_minutes=5,
        )
    )

    # Алерты для ML модели
    alert_manager.add_rule(
        AlertRule(
            name="low_model_accuracy",
            metric_name="ml.model.accuracy",
            condition="<",
            threshold=0.8,
            severity=AlertSeverity.HIGH,
            description="Низкая точность ML модели",
            cooldown_minutes=30,
        )
    )

    # Алерты для базы данных
    alert_manager.add_rule(
        AlertRule(
            name="high_db_connection_time",
            metric_name="db.connection.duration",
            condition=">",
            threshold=2.0,
            severity=AlertSeverity.MEDIUM,
            description="Медленное подключение к БД",
            cooldown_minutes=15,
        )
    )


def get_system_metrics() -> Dict[str, Any]:
    """Получает системные метрики"""
    return dashboard.get_dashboard_data()


def check_alerts():
    """Проверяет алерты"""
    alert_manager.check_alerts(metrics_collector)
