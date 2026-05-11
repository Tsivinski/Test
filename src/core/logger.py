"""Structured logging wrapper with correlation ID support."""
import logging
from typing import Optional, Dict, Any

from src.monitoring.logging import (
    get_logger as get_structured_logger,
    correlation_id_var,
    set_correlation_id,
    get_correlation_id
)


class StructuredLogger:
    """Wrapper for structured logging with convenience methods."""
    
    def __init__(self, name: str):
        self.logger = get_structured_logger(name)
        self.name = name
    
    def _add_context(self, extra: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """Add correlation ID and other context to log extra."""
        context = extra or {}
        
        # Add correlation ID if available
        correlation_id = get_correlation_id()
        if correlation_id:
            context['correlation_id'] = correlation_id
        
        return context
    
    def debug(self, message: str, **kwargs):
        """Log debug message with context."""
        extra = self._add_context(kwargs)
        self.logger.debug(message, extra=extra)
    
    def info(self, message: str, **kwargs):
        """Log info message with context."""
        extra = self._add_context(kwargs)
        self.logger.info(message, extra=extra)
    
    def warning(self, message: str, **kwargs):
        """Log warning message with context."""
        extra = self._add_context(kwargs)
        self.logger.warning(message, extra=extra)
    
    def error(self, message: str, exc_info=None, **kwargs):
        """Log error message with context."""
        extra = self._add_context(kwargs)
        self.logger.error(message, exc_info=exc_info, extra=extra)
    
    def critical(self, message: str, exc_info=None, **kwargs):
        """Log critical message with context."""
        extra = self._add_context(kwargs)
        self.logger.critical(message, exc_info=exc_info, extra=extra)


def get_logger(name: str) -> StructuredLogger:
    """Get a structured logger instance."""
    return StructuredLogger(name)


# Export correlation ID functions for convenience
__all__ = [
    'get_logger',
    'StructuredLogger',
    'set_correlation_id',
    'get_correlation_id',
]

