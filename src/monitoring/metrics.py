"""
Prometheus metrics collection for PDF Check Auth Bot.
"""
import time
from functools import wraps
from typing import Dict, Any, Optional

from prometheus_client import (
    Counter, Histogram, Gauge, Info, CollectorRegistry, 
    generate_latest, CONTENT_TYPE_LATEST, start_http_server
)

from src.config import PROMETHEUS_ENABLED, PROMETHEUS_PORT


class MetricsCollector:
    """Centralized metrics collection for the application."""
    
    def __init__(self):
        self.registry = CollectorRegistry()
        self._initialize_metrics()
    
    def _initialize_metrics(self):
        """Initialize all Prometheus metrics."""
        
        # HTTP Request Metrics
        self.http_requests_total = Counter(
            'http_requests_total',
            'Total HTTP requests',
            ['method', 'endpoint', 'status_code'],
            registry=self.registry
        )
        
        self.http_request_duration = Histogram(
            'http_request_duration_seconds',
            'HTTP request duration in seconds',
            ['method', 'endpoint'],
            registry=self.registry
        )
        
        # Application Metrics
        self.app_checks_processed_total = Counter(
            'app_checks_processed_total',
            'Total checks processed',
            ['company_id', 'status'],
            registry=self.registry
        )
        
        self.app_ml_predictions_total = Counter(
            'app_ml_predictions_total',
            'Total ML predictions made',
            ['model_type', 'prediction_type'],
            registry=self.registry
        )
        
        self.app_ml_prediction_duration = Histogram(
            'app_ml_prediction_duration_seconds',
            'ML prediction duration in seconds',
            ['model_type'],
            registry=self.registry
        )
        
        # Database Metrics
        self.db_queries_total = Counter(
            'db_queries_total',
            'Total database queries',
            ['operation', 'table'],
            registry=self.registry
        )
        
        self.db_query_duration = Histogram(
            'db_query_duration_seconds',
            'Database query duration in seconds',
            ['operation', 'table'],
            registry=self.registry
        )
        
        # Bot Metrics
        self.bot_messages_total = Counter(
            'bot_messages_total',
            'Total bot messages processed',
            ['message_type', 'status'],
            registry=self.registry
        )
        
        self.bot_users_active = Gauge(
            'bot_users_active',
            'Number of active bot users',
            registry=self.registry
        )
        
        # System Metrics
        self.system_memory_usage = Gauge(
            'system_memory_usage_bytes',
            'System memory usage in bytes',
            registry=self.registry
        )
        
        self.system_cpu_usage = Gauge(
            'system_cpu_usage_percent',
            'System CPU usage percentage',
            registry=self.registry
        )
        
        # Error Metrics
        self.errors_total = Counter(
            'errors_total',
            'Total errors',
            ['error_type', 'component'],
            registry=self.registry
        )
        
        # ML Model Metrics
        self.ml_model_accuracy = Gauge(
            'ml_model_accuracy',
            'ML model accuracy',
            ['model_type', 'version'],
            registry=self.registry
        )
        
        self.ml_model_inference_time = Histogram(
            'ml_model_inference_time_seconds',
            'ML model inference time',
            ['model_type'],
            registry=self.registry
        )
        
        # Application Info
        self.app_info = Info(
            'app_info',
            'Application information',
            registry=self.registry
        )
        
        # Set application info
        self.app_info.info({
            'version': '1.0.0',
            'name': 'pdf-check-auth-bot',
            'environment': 'development'
        })
    
    def record_http_request(self, method: str, endpoint: str, status_code: int, duration: float):
        """Record HTTP request metrics."""
        self.http_requests_total.labels(
            method=method,
            endpoint=endpoint,
            status_code=str(status_code)
        ).inc()
        
        self.http_request_duration.labels(
            method=method,
            endpoint=endpoint
        ).observe(duration)
    
    def record_check_processed(self, company_id: str, status: str):
        """Record check processing metrics."""
        self.app_checks_processed_total.labels(
            company_id=company_id,
            status=status
        ).inc()
    
    def record_ml_prediction(self, model_type: str, prediction_type: str, duration: float):
        """Record ML prediction metrics."""
        self.app_ml_predictions_total.labels(
            model_type=model_type,
            prediction_type=prediction_type
        ).inc()
        
        self.app_ml_prediction_duration.labels(
            model_type=model_type
        ).observe(duration)
    
    def record_db_query(self, operation: str, table: str, duration: float):
        """Record database query metrics."""
        self.db_queries_total.labels(
            operation=operation,
            table=table
        ).inc()
        
        self.db_query_duration.labels(
            operation=operation,
            table=table
        ).observe(duration)
    
    def record_bot_message(self, message_type: str, status: str):
        """Record bot message metrics."""
        self.bot_messages_total.labels(
            message_type=message_type,
            status=status
        ).inc()
    
    def record_error(self, error_type: str, component: str):
        """Record error metrics."""
        self.errors_total.labels(
            error_type=error_type,
            component=component
        ).inc()
    
    def update_model_accuracy(self, model_type: str, version: str, accuracy: float):
        """Update ML model accuracy metric."""
        self.ml_model_accuracy.labels(
            model_type=model_type,
            version=version
        ).set(accuracy)
    
    def record_model_inference(self, model_type: str, duration: float):
        """Record ML model inference time."""
        self.ml_model_inference_time.labels(
            model_type=model_type
        ).observe(duration)
    
    def get_metrics(self) -> str:
        """Get metrics in Prometheus format."""
        return generate_latest(self.registry).decode('utf-8')
    
    def start_server(self):
        """Start Prometheus metrics server."""
        if PROMETHEUS_ENABLED:
            start_http_server(PROMETHEUS_PORT, registry=self.registry)


# Global metrics collector instance
metrics = MetricsCollector()


def track_request_metrics(func):
    """Decorator to track HTTP request metrics."""
    @wraps(func)
    def wrapper(*args, **kwargs):
        start_time = time.time()
        status_code = 200
        
        try:
            result = func(*args, **kwargs)
            return result
        except Exception as e:
            status_code = 500
            raise
        finally:
            duration = time.time() - start_time
            
            # Extract method and endpoint from Flask request if available
            try:
                from flask import request
                method = request.method
                endpoint = request.endpoint or request.path
            except:
                method = "UNKNOWN"
                endpoint = func.__name__
            
            metrics.record_http_request(method, endpoint, status_code, duration)
    
    return wrapper


def track_ml_prediction(model_type: str):
    """Decorator to track ML prediction metrics."""
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            start_time = time.time()
            
            try:
                result = func(*args, **kwargs)
                prediction_type = "success"
                return result
            except Exception as e:
                prediction_type = "error"
                metrics.record_error("ml_prediction_error", model_type)
                raise
            finally:
                duration = time.time() - start_time
                metrics.record_ml_prediction(model_type, prediction_type, duration)
                metrics.record_model_inference(model_type, duration)
        
        return wrapper
    return decorator


def track_db_query(operation: str, table: str):
    """Decorator to track database query metrics."""
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            start_time = time.time()
            
            try:
                result = func(*args, **kwargs)
                return result
            except Exception as e:
                metrics.record_error("db_query_error", table)
                raise
            finally:
                duration = time.time() - start_time
                metrics.record_db_query(operation, table, duration)
        
        return wrapper
    return decorator
