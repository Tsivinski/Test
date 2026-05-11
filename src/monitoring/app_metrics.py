"""Единый экземпляр MetricsCollector для middleware и /metrics."""
from src.monitoring.metrics import MetricsCollector

metrics_collector = MetricsCollector()
