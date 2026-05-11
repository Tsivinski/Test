"""Middleware for automatic Prometheus metrics collection."""
import time
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

from src.monitoring.app_metrics import metrics_collector
from src.monitoring.request_stats import record_request


class MetricsMiddleware(BaseHTTPMiddleware):
    """Middleware to automatically collect HTTP metrics."""

    async def dispatch(self, request: Request, call_next):
        start_time = time.time()

        try:
            response: Response = await call_next(request)

            duration = time.time() - start_time

            metrics_collector.http_request_duration.labels(
                method=request.method,
                endpoint=request.url.path,
            ).observe(duration)

            metrics_collector.http_requests_total.labels(
                method=request.method,
                endpoint=request.url.path,
                status_code=response.status_code,
            ).inc()

            record_request(response.status_code)

            return response

        except Exception:
            metrics_collector.http_requests_total.labels(
                method=request.method,
                endpoint=request.url.path,
                status_code=500,
            ).inc()
            record_request(500)
            raise
