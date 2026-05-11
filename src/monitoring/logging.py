"""
Structured logging with correlation ID support for PDF Check Auth Bot.
"""
import json
import logging
import logging.handlers
import sys
import uuid
from contextvars import ContextVar
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, Optional

from src.config import (
    LOG_LEVEL, LOG_FORMAT, LOG_FILE, LOG_MAX_BYTES, LOG_BACKUP_COUNT,
    ENABLE_CORRELATION_ID
)


# Context variable for correlation ID
correlation_id_var: ContextVar[Optional[str]] = ContextVar('correlation_id', default=None)


class CorrelationIDFilter(logging.Filter):
    """Filter to add correlation ID to log records."""
    
    def filter(self, record):
        correlation_id = correlation_id_var.get()
        if correlation_id:
            record.correlation_id = correlation_id
        else:
            record.correlation_id = "no-correlation-id"
        return True


class JSONFormatter(logging.Formatter):
    """JSON formatter for structured logging."""
    
    def format(self, record):
        log_entry = {
            'timestamp': datetime.utcnow().isoformat() + 'Z',
            'level': record.levelname,
            'logger': record.name,
            'message': record.getMessage(),
            'correlation_id': getattr(record, 'correlation_id', 'no-correlation-id'),
            'module': record.module,
            'function': record.funcName,
            'line': record.lineno,
        }
        
        # Add exception info if present
        if record.exc_info:
            log_entry['exception'] = self.formatException(record.exc_info)
        
        # Add extra fields
        if hasattr(record, 'extra_fields'):
            log_entry.update(record.extra_fields)
        
        # Add request info if available
        if hasattr(record, 'request_info'):
            log_entry['request'] = record.request_info
        
        return json.dumps(log_entry, ensure_ascii=False)


class StandardFormatter(logging.Formatter):
    """Standard text formatter with correlation ID."""
    
    def __init__(self):
        super().__init__(
            fmt='%(asctime)s - %(name)s - %(levelname)s - [%(correlation_id)s] - %(message)s',
            datefmt='%Y-%m-%d %H:%M:%S'
        )


def get_correlation_id() -> str:
    """Get current correlation ID or generate a new one."""
    correlation_id = correlation_id_var.get()
    if not correlation_id:
        correlation_id = str(uuid.uuid4())
        correlation_id_var.set(correlation_id)
    return correlation_id


def set_correlation_id(correlation_id: str):
    """Set correlation ID for current context."""
    correlation_id_var.set(correlation_id)


def clear_correlation_id():
    """Clear correlation ID for current context."""
    correlation_id_var.set(None)


def setup_logging(
    log_level: str = LOG_LEVEL,
    log_format: str = LOG_FORMAT,
    log_file: str = LOG_FILE,
    max_bytes: int = LOG_MAX_BYTES,
    backup_count: int = LOG_BACKUP_COUNT
):
    """Setup structured logging configuration."""
    
    # Create logs directory if it doesn't exist
    log_path = Path(log_file)
    log_path.parent.mkdir(parents=True, exist_ok=True)
    
    # Configure root logger
    root_logger = logging.getLogger()
    root_logger.setLevel(getattr(logging, log_level.upper()))
    
    # Clear existing handlers
    root_logger.handlers.clear()
    
    # Console handler
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(getattr(logging, log_level.upper()))
    
    # File handler with rotation
    file_handler = logging.handlers.RotatingFileHandler(
        log_file,
        maxBytes=max_bytes,
        backupCount=backup_count
    )
    file_handler.setLevel(getattr(logging, log_level.upper()))
    
    # Set formatters
    if log_format.lower() == 'json':
        console_formatter = JSONFormatter()
        file_formatter = JSONFormatter()
    else:
        console_formatter = StandardFormatter()
        file_formatter = StandardFormatter()
    
    console_handler.setFormatter(console_formatter)
    file_handler.setFormatter(file_formatter)
    
    # Add correlation ID filter
    if ENABLE_CORRELATION_ID:
        correlation_filter = CorrelationIDFilter()
        console_handler.addFilter(correlation_filter)
        file_handler.addFilter(correlation_filter)
    
    # Add handlers to root logger
    root_logger.addHandler(console_handler)
    root_logger.addHandler(file_handler)
    
    # Configure specific loggers
    logging.getLogger('werkzeug').setLevel(logging.WARNING)
    logging.getLogger('urllib3').setLevel(logging.WARNING)
    logging.getLogger('telegram').setLevel(logging.WARNING)
    
    # Log startup message
    logger = logging.getLogger(__name__)
    logger.info("Logging system initialized", extra={
        'extra_fields': {
            'log_level': log_level,
            'log_format': log_format,
            'log_file': log_file,
            'correlation_id_enabled': ENABLE_CORRELATION_ID
        }
    })


def get_logger(name: str) -> logging.Logger:
    """Get logger with correlation ID support."""
    return logging.getLogger(name)


def log_with_context(
    logger: logging.Logger,
    level: int,
    message: str,
    extra_fields: Optional[Dict[str, Any]] = None,
    request_info: Optional[Dict[str, Any]] = None
):
    """Log message with additional context."""
    extra = {}
    
    if extra_fields:
        extra['extra_fields'] = extra_fields
    
    if request_info:
        extra['request_info'] = request_info
    
    logger.log(level, message, extra=extra)


def log_api_call(
    logger: logging.Logger,
    method: str,
    endpoint: str,
    status_code: int,
    duration: float,
    user_id: Optional[str] = None,
    request_size: Optional[int] = None,
    response_size: Optional[int] = None
):
    """Log API call with structured information."""
    extra_fields = {
        'api_method': method,
        'api_endpoint': endpoint,
        'status_code': status_code,
        'duration_ms': round(duration * 1000, 2),
        'user_id': user_id,
        'request_size': request_size,
        'response_size': response_size
    }
    
    log_with_context(
        logger,
        logging.INFO,
        f"API call: {method} {endpoint} -> {status_code} ({duration:.3f}s)",
        extra_fields=extra_fields
    )


def log_ml_prediction(
    logger: logging.Logger,
    model_type: str,
    prediction_type: str,
    duration: float,
    confidence: Optional[float] = None,
    input_features: Optional[Dict[str, Any]] = None
):
    """Log ML prediction with structured information."""
    extra_fields = {
        'model_type': model_type,
        'prediction_type': prediction_type,
        'duration_ms': round(duration * 1000, 2),
        'confidence': confidence,
        'input_features_count': len(input_features) if input_fields else 0
    }
    
    log_with_context(
        logger,
        logging.INFO,
        f"ML prediction: {model_type} -> {prediction_type} ({duration:.3f}s)",
        extra_fields=extra_fields
    )


def log_database_query(
    logger: logging.Logger,
    operation: str,
    table: str,
    duration: float,
    rows_affected: Optional[int] = None,
    query_type: Optional[str] = None
):
    """Log database query with structured information."""
    extra_fields = {
        'db_operation': operation,
        'db_table': table,
        'duration_ms': round(duration * 1000, 2),
        'rows_affected': rows_affected,
        'query_type': query_type
    }
    
    log_with_context(
        logger,
        logging.DEBUG,
        f"DB query: {operation} on {table} ({duration:.3f}s)",
        extra_fields=extra_fields
    )


def log_error(
    logger: logging.Logger,
    error_type: str,
    error_message: str,
    component: str,
    exception: Optional[Exception] = None,
    context: Optional[Dict[str, Any]] = None
):
    """Log error with structured information."""
    extra_fields = {
        'error_type': error_type,
        'component': component,
        'context': context or {}
    }
    
    log_with_context(
        logger,
        logging.ERROR,
        f"Error in {component}: {error_message}",
        extra_fields=extra_fields
    )
    
    if exception:
        logger.exception(f"Exception details for {error_type}", extra=extra)


# Initialize logging on import
setup_logging()
