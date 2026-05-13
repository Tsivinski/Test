"""Синхронная публикация прогресса обработки в Redis (канал websocket_events) без asyncio."""
from __future__ import annotations

import json
import logging
from datetime import datetime

logger = logging.getLogger(__name__)


def notify_document_processing_sync(document_id_str: str, progress: int, stage: str = "") -> None:
    """
    Уведомление клиентов о ходе проверки (document_processing).
    Использует тот же JSON-формат, что и EventPublisher.publish_event.
    """
    try:
        from src.db.database import SessionLocal
        from src.models import Document
        from src.utils.redis_client import get_redis_client

        rc = get_redis_client()
        if not rc.is_healthy():
            return

        db = SessionLocal()
        try:
            doc = db.query(Document).filter(Document.document_id == document_id_str).first()
            if not doc:
                return
            event = {
                "type": "document_processing",
                "data": {
                    "document_id": document_id_str,
                    "progress": int(max(0, min(100, progress))),
                    "stage": stage or "",
                },
                "user_id": doc.user_id,
                "timestamp": datetime.utcnow().isoformat(),
            }
            rc.publish("websocket_events", json.dumps(event, ensure_ascii=False))
        finally:
            db.close()
    except Exception as e:
        logger.debug("notify_document_processing_sync skipped: %s", e)
