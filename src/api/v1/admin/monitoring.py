"""Admin endpoints for system monitoring."""
from __future__ import annotations

import logging
import platform
from datetime import datetime, timedelta
from typing import Any, Dict, Iterator, List, Optional, Tuple

import psutil
from fastapi import APIRouter, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from src.api.dependencies.rbac import require_role
from src.db.database import get_db
from src.models import Document, SystemLog, User
from src.monitoring.request_stats import get_traffic_summary
from src.utils.redis_client import get_redis_client

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/admin/monitoring", tags=["admin", "monitoring"])

CELERY_QUEUE_NAMES = ("default", "pdf_processing", "ml_processing", "notifications")


def _disk_usage_safe():
    for path in ("/", "C:\\", "C:"):
        try:
            return psutil.disk_usage(path)
        except OSError:
            continue
    raise OSError("disk_usage: no suitable path")


def _active_connections_count() -> int:
    try:
        conns = psutil.net_connections(kind="inet")
        return sum(1 for c in conns if c.status == "ESTABLISHED")
    except (psutil.AccessDenied, AttributeError):
        return 0


@router.get("/system")
async def get_system_metrics(current_user: User = Depends(require_role("admin"))):
    """
    Метрики хоста (CPU, RAM, диск) + скользящее окно HTTP (запросов/мин, % ошибок).
    """
    try:
        cpu_percent = psutil.cpu_percent(interval=0.25)
        memory = psutil.virtual_memory()
        disk = _disk_usage_safe()
        traffic = get_traffic_summary(60)

        return {
            "cpu": {
                "usage_percent": cpu_percent,
                "count": psutil.cpu_count(),
            },
            "memory": {
                "total_gb": round(memory.total / (1024**3), 2),
                "used_gb": round(memory.used / (1024**3), 2),
                "usage_percent": memory.percent,
                "available_gb": round(memory.available / (1024**3), 2),
            },
            "disk": {
                "total_gb": round(disk.total / (1024**3), 2),
                "used_gb": round(disk.used / (1024**3), 2),
                "usage_percent": round(disk.used / disk.total * 100, 2),
                "free_gb": round(disk.free / (1024**3), 2),
            },
            "traffic": {
                "requests_per_minute": traffic["requests_per_minute"],
                "error_rate_percent": traffic["error_rate_percent"],
                "window_seconds": traffic["window_seconds"],
            },
            "active_connections": _active_connections_count(),
            "system": {
                "platform": platform.system(),
                "platform_release": platform.release(),
                "python_version": platform.python_version(),
            },
            "timestamp": datetime.utcnow().isoformat(),
        }
    except Exception as e:
        traffic = get_traffic_summary(60)
        return {
            "cpu": {"usage_percent": 0.0, "count": 0},
            "memory": {
                "total_gb": 0,
                "used_gb": 0,
                "usage_percent": 0.0,
                "available_gb": 0,
            },
            "disk": {
                "total_gb": 0,
                "used_gb": 0,
                "usage_percent": 0.0,
                "free_gb": 0,
            },
            "traffic": {
                "requests_per_minute": traffic["requests_per_minute"],
                "error_rate_percent": traffic["error_rate_percent"],
                "window_seconds": traffic["window_seconds"],
            },
            "active_connections": 0,
            "system": {
                "platform": "unknown",
                "platform_release": "unknown",
                "python_version": platform.python_version(),
            },
            "timestamp": datetime.utcnow().isoformat(),
            "error": str(e),
        }


def _routing_matches_queue(routing_key: Optional[str], queue_name: str) -> bool:
    rk = (routing_key or "").strip()
    if queue_name == "default":
        return rk in ("", "celery", "default")
    return rk == queue_name


def _iter_tasks_from_worker_map(payload: Optional[Dict[str, Any]]) -> Iterator[dict]:
    if not payload:
        return
    for _worker, tasks in payload.items():
        if not tasks:
            continue
        for task in tasks:
            if isinstance(task, dict):
                yield task


def _iter_tasks_from_scheduled(payload: Optional[Dict[str, Any]]) -> Iterator[dict]:
    if not payload:
        return
    for _worker, entries in payload.items():
        if not entries:
            continue
        for entry in entries:
            if not isinstance(entry, dict):
                continue
            req = entry.get("request")
            if isinstance(req, dict):
                yield req
            else:
                yield entry


def _count_tasks_for_queue(tasks: Iterator[dict], queue_name: str) -> int:
    n = 0
    for task in tasks:
        info = task.get("delivery_info") or {}
        rk = info.get("routing_key")
        if _routing_matches_queue(rk, queue_name):
            n += 1
    return n


def _redis_llen_queue(queue_name: str) -> int:
    try:
        rc = get_redis_client()
        if not rc.is_healthy():
            return 0
        return int(rc.client.llen(queue_name))
    except Exception as e:
        logger.debug("redis llen %s: %s", queue_name, e)
        return 0


def _collect_queue_metrics() -> Tuple[List[dict], List[str], bool, bool, Optional[str]]:
    """queues, worker_names, broker_reachable, inspect_replied, status_message"""
    broker_reachable = False
    try:
        rc = get_redis_client()
        broker_reachable = rc.is_healthy()
    except Exception as e:
        logger.debug("redis health: %s", e)

    active_map: Optional[Dict[str, Any]] = None
    reserved_map: Optional[Dict[str, Any]] = None
    scheduled_map: Optional[Dict[str, Any]] = None
    stats_map: Optional[Dict[str, Any]] = None
    inspect_replied = False
    status_message: Optional[str] = None

    try:
        from src.celery_app import app as celery_app

        insp = celery_app.control.inspect(timeout=1.5)
        if insp is not None:
            active_map = insp.active()
            reserved_map = insp.reserved()
            scheduled_map = insp.scheduled()
            stats_map = insp.stats()
            if any(x is not None for x in (active_map, reserved_map, scheduled_map, stats_map)):
                inspect_replied = True
    except Exception as e:
        logger.warning("Celery inspect failed: %s", e)
        status_message = f"Inspect Celery недоступен: {e}"

    worker_names: List[str] = []
    if stats_map:
        worker_names = sorted(stats_map.keys())
    elif active_map:
        worker_names = sorted(active_map.keys())
    elif reserved_map:
        worker_names = sorted(reserved_map.keys())

    workers_online = len(worker_names)

    if broker_reachable and not inspect_replied and not status_message:
        status_message = (
            "Брокер Redis доступен, но воркеры Celery не ответили на inspect "
            "(убедитесь, что запущен celery worker)."
        )

    queues_out: List[dict] = []
    for qname in CELERY_QUEUE_NAMES:
        active_n = _count_tasks_for_queue(_iter_tasks_from_worker_map(active_map), qname)
        reserved_n = _count_tasks_for_queue(_iter_tasks_from_worker_map(reserved_map), qname)
        scheduled_n = _count_tasks_for_queue(_iter_tasks_from_scheduled(scheduled_map), qname)
        redis_depth = _redis_llen_queue(qname)
        pending = max(redis_depth, reserved_n + scheduled_n)
        queues_out.append(
            {
                "name": qname,
                "size": pending,
                "active_tasks": active_n,
                "redis_depth": redis_depth,
                "reserved": reserved_n,
                "scheduled": scheduled_n,
            }
        )

    return queues_out, worker_names, broker_reachable, inspect_replied, status_message


@router.get("/queues")
async def get_queue_status(current_user: User = Depends(require_role("admin"))):
    """Очереди Celery: inspect + глубина списков Redis (Kombu)."""
    queues, workers, broker_ok, inspect_ok, msg = _collect_queue_metrics()
    return {
        "mock": False,
        "broker_reachable": broker_ok,
        "inspect_replied": inspect_ok,
        "workers_online": len(workers),
        "workers": workers,
        "queues": [
            {"name": q["name"], "size": q["size"], "active_tasks": q["active_tasks"]} for q in queues
        ],
        "queues_detail": queues,
        "message": msg,
        "timestamp": datetime.utcnow().isoformat(),
    }


@router.get("/errors")
async def get_recent_errors(
    limit: int = 50,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("admin")),
):
    """Последние записи system_logs уровня ERROR/CRITICAL."""
    since = datetime.utcnow() - timedelta(hours=24)

    error_logs = (
        db.query(SystemLog)
        .filter(
            SystemLog.level.in_(["ERROR", "CRITICAL"]),
            SystemLog.timestamp >= since,
        )
        .order_by(SystemLog.timestamp.desc())
        .limit(limit)
        .all()
    )

    return {
        "errors": [
            {
                "id": log.id,
                "level": log.level,
                "message": log.message,
                "source": log.category or log.logger,
                "timestamp": log.timestamp.isoformat() if log.timestamp else None,
                "details": log.error_message or (log.context if log.context is not None else None),
            }
            for log in error_logs
        ],
        "total": len(error_logs),
    }


@router.get("/health")
async def get_health_status(
    db: Session = Depends(get_db),
    current_user: User = Depends(require_role("admin")),
):
    """Сводная проверка компонентов."""
    try:
        db.execute(text("SELECT 1"))
        database_healthy = True
        database_error = None
    except Exception as e:
        database_healthy = False
        database_error = str(e)

    redis_healthy = False
    redis_error = None
    try:
        rc = get_redis_client()
        redis_healthy = rc.is_healthy()
    except Exception as e:
        redis_error = str(e)
        redis_healthy = False

    recent_docs = (
        db.query(Document)
        .filter(Document.created_at >= datetime.utcnow() - timedelta(hours=1))
        .count()
    )

    overall_healthy = database_healthy and redis_healthy

    return {
        "status": "healthy" if overall_healthy else "unhealthy",
        "components": {
            "database": {
                "status": "healthy" if database_healthy else "unhealthy",
                "error": database_error,
            },
            "redis": {
                "status": "healthy" if redis_healthy else "unhealthy",
                "error": redis_error,
            },
            "api": {
                "status": "healthy",
                "recent_documents": recent_docs,
            },
        },
        "timestamp": datetime.utcnow().isoformat(),
    }
