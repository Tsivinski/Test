"""Main FastAPI application."""
import logging
import os

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError

from src.core.config import settings
from src.middleware.rate_limiter_fastapi import RateLimitMiddleware
from src.middleware.correlation_id import CorrelationIdMiddleware
from src.middleware.metrics_middleware import MetricsMiddleware
from src.monitoring.app_metrics import metrics_collector
from src.api.exceptions import APIError
from prometheus_client import generate_latest, CONTENT_TYPE_LATEST
from fastapi.responses import Response
from src.api.v1.auth.routes import router as auth_router
from src.api.v1.auth.api_keys import router as api_keys_router
from src.api.v1.auth.sessions import router as sessions_router
from src.api.v1.documents.routes import router as documents_router
from src.api.v1.documents.upload import router as upload_router
from src.api.v1.users.routes import router as users_router
from src.api.v1.companies.routes import router as companies_router
from src.api.v1.settings.routes import router as settings_router
from src.api.v1.ml.inference import router as ml_router
from src.api.v1.ml.explain import router as ml_explain_router
from src.api.v1.export.routes import router as export_router
from src.api.v1.websocket.routes import router as websocket_router
from src.api.v1.analytics.routes import router as analytics_router
from src.api.v1.admin.models import router as admin_models_router
from src.api.v1.admin.monitoring import router as admin_monitoring_router
from src.api.v1.admin.bank_pdf_metadata_rules import router as admin_bank_pdf_meta_router
from src.api.v1.admin.reference_receipt_templates import router as admin_ref_templates_router
from src.api.v1.health import router as health_router
from src.api.internal_error import (
    log_unhandled_exception,
    persist_system_log,
    resolve_incident_id,
)
from src.utils.logging_config import setup_logging

app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="PDF Check Auth Bot API",
    docs_url="/docs" if settings.DEBUG else None,
    redoc_url="/redoc" if settings.DEBUG else None,
)


@app.on_event("startup")
async def _startup_logging() -> None:
    """Файл + консоль: см. settings.LOG_FILE, LOG_LEVEL."""
    level_name = (settings.LOG_LEVEL or "INFO").upper()
    level = getattr(logging, level_name, logging.INFO)
    setup_logging(log_file=str(settings.LOG_FILE), level=level)
    log = logging.getLogger("src.api")
    log.info(
        "Logging initialized file=%s level=%s",
        settings.LOG_FILE,
        level_name,
    )
    from src.db.init_schema import init_schema

    init_schema()

    try:
        from src.db.database import SessionLocal
        from src.services.pdf_metadata_allowlist_cache import refresh_pdf_metadata_allowlist_from_db

        _db = SessionLocal()
        try:
            refresh_pdf_metadata_allowlist_from_db(_db)
        finally:
            _db.close()
    except Exception as ex:
        log.warning("PDF metadata allowlist preload skipped: %s", ex)

    from src.services.redis_websocket_bridge import start_redis_websocket_bridge

    start_redis_websocket_bridge()


@app.on_event("shutdown")
async def _shutdown_redis_bridge() -> None:
    from src.services.redis_websocket_bridge import stop_redis_websocket_bridge

    await stop_redis_websocket_bridge()


def _cors_allow_origins() -> list[str]:
    """Разрешённые Origin для браузера (нельзя ['*'] вместе с allow_credentials=True)."""
    env_list = os.getenv("CORS_ORIGINS", "").strip()
    if env_list:
        return [o.strip() for o in env_list.split(",") if o.strip()]
    dev = settings.DEBUG or settings.ENVIRONMENT.lower() in (
        "development",
        "dev",
        "local",
    )
    if dev:
        return [
            "http://localhost:3000",
            "http://127.0.0.1:3000",
            "http://localhost:5173",
            "http://127.0.0.1:5173",
        ]
    return []


# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=_cors_allow_origins(),
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Correlation ID middleware
app.add_middleware(CorrelationIdMiddleware)

# Metrics middleware
app.add_middleware(MetricsMiddleware)

# Rate limiting middleware
if not settings.DEBUG:
    app.add_middleware(RateLimitMiddleware)

# Регистрация роутеров
app.include_router(auth_router, prefix="/api/v1")
app.include_router(api_keys_router, prefix="/api/v1/auth")
app.include_router(sessions_router, prefix="/api/v1/auth")
app.include_router(documents_router, prefix="/api/v1")
app.include_router(upload_router, prefix="/api/v1/documents", tags=["documents"])
app.include_router(users_router, prefix="/api/v1")
app.include_router(companies_router, prefix="/api/v1")
app.include_router(settings_router, prefix="/api/v1")
app.include_router(ml_router, prefix="/api/v1")
app.include_router(ml_explain_router, prefix="/api/v1")
app.include_router(export_router, prefix="/api/v1")
app.include_router(websocket_router)
app.include_router(analytics_router, prefix="/api/v1")
app.include_router(admin_models_router, prefix="/api/v1")
app.include_router(admin_monitoring_router, prefix="/api/v1")
app.include_router(admin_bank_pdf_meta_router, prefix="/api/v1")
app.include_router(admin_ref_templates_router, prefix="/api/v1")
app.include_router(health_router, prefix="/api/v1")


@app.get("/")
async def root():
    """Root endpoint."""
    return {
        "name": settings.APP_NAME,
        "version": settings.APP_VERSION,
        "status": "running"
    }


@app.get("/health")
async def health():
    """Health check endpoint."""
    return {"status": "healthy"}


@app.get("/metrics")
async def metrics():
    """
    Prometheus metrics endpoint.
    
    Returns metrics in Prometheus exposition format.
    """
    return Response(
        content=generate_latest(metrics_collector.registry),
        media_type=CONTENT_TYPE_LATEST
    )


@app.exception_handler(APIError)
async def api_error_handler(request: Request, exc: APIError):
    """Обработчик API ошибок."""
    return JSONResponse(
        status_code=exc.status_code,
        content=exc.detail
    )


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    """Обработчик ошибок валидации."""
    return JSONResponse(
        status_code=400,
        content={
            "error_code": "VALIDATION_ERROR",
            "message": "Validation error",
            "details": exc.errors()
        }
    )


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    """Глобальный обработчик исключений."""
    incident_id = resolve_incident_id(request)
    log_unhandled_exception(request, exc, incident_id)
    persist_system_log(request, exc, incident_id)

    payload = {
        "error_code": "INTERNAL_ERROR",
        "message": "Internal server error",
        "details": str(exc) if settings.DEBUG else "An error occurred",
        "incident_id": incident_id,
    }
    return JSONResponse(
        status_code=500,
        content=payload,
        headers={"X-Correlation-ID": incident_id},
    )

