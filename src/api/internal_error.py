"""Сохранение и логирование необработанных ошибок HTTP (500)."""
from __future__ import annotations

import logging
import traceback
import uuid
from typing import Any

from fastapi import Request

from src.core.config import settings

logger = logging.getLogger("src.api.internal_error")


def resolve_incident_id(request: Request) -> str:
    """Идентификатор для связи ответа клиенту, заголовка X-Correlation-ID и записей в логе/БД."""
    cid = getattr(request.state, "correlation_id", None)
    if cid and isinstance(cid, str) and cid.strip():
        return cid.strip()[:80]
    return str(uuid.uuid4())


def log_unhandled_exception(request: Request, exc: Exception, incident_id: str) -> None:
    """Пишет в настроенные handlers (файл + консоль) полный traceback и контекст запроса."""
    client_host = request.client.host if request.client else None
    logger.error(
        "Unhandled %s %s incident_id=%s client=%s error_type=%s",
        request.method,
        request.url.path,
        incident_id,
        client_host,
        type(exc).__name__,
        exc_info=(type(exc), exc, exc.__traceback__),
    )


def persist_system_log(request: Request, exc: Exception, incident_id: str) -> None:
    """
    Краткая запись в system_logs для админки / расследований.
    Не должен ломать ответ 500 при сбое БД.
    """
    try:
        from src.db.database import SessionLocal
        from src.models.system_log import SystemLog
    except Exception:
        return

    st_lines = traceback.format_exception(type(exc), exc, exc.__traceback__)
    st = "".join(st_lines)
    max_len = 31000
    if len(st) > max_len:
        st = st[:max_len] + "\n… [truncated]"

    ctx: dict[str, Any] = {
        "method": request.method,
        "path": request.url.path,
    }
    if settings.DEBUG:
        try:
            ctx["query"] = dict(request.query_params)
        except Exception:
            pass

    try:
        db = SessionLocal()
        try:
            row = SystemLog(
                level="ERROR",
                logger="api.unhandled",
                category="HTTP_500",
                message=f"{request.method} {request.url.path}"[:2000],
                correlation_id=incident_id[:50],
                context=ctx,
                error_type=type(exc).__name__[:100],
                error_message=str(exc)[:2000],
                stack_trace=st,
                ip_address=(request.client.host if request.client else None),
                user_agent=(request.headers.get("user-agent", "")[:2000] or None),
            )
            db.add(row)
            db.commit()
        finally:
            db.close()
    except Exception:
        logger.warning(
            "Could not persist SystemLog for incident_id=%s",
            incident_id,
            exc_info=True,
        )
