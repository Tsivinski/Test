"""Подписка на Redis канал websocket_events и доставка в WebSocket (ConnectionManager)."""
from __future__ import annotations

import asyncio
import json
import logging
from typing import Any, Optional

logger = logging.getLogger(__name__)

_bridge_task: Optional[asyncio.Task[Any]] = None


async def _redis_listen_loop() -> None:
    try:
        import redis.asyncio as aioredis
    except ImportError:
        logger.warning("redis.asyncio unavailable; Redis→WebSocket bridge disabled")
        return

    from src.core.config import settings
    from src.services.websocket_service import manager

    client = aioredis.Redis(
        host=settings.REDIS_HOST,
        port=settings.REDIS_PORT,
        decode_responses=True,
    )
    pubsub = client.pubsub()
    await pubsub.subscribe("websocket_events")
    try:
        async for raw in pubsub.listen():
            if not isinstance(raw, dict) or raw.get("type") != "message":
                continue
            data = raw.get("data")
            if not data or not isinstance(data, str):
                continue
            try:
                event = json.loads(data)
            except json.JSONDecodeError:
                continue
            evt_type = event.get("type")
            if not evt_type:
                continue
            out: dict[str, Any] = {
                "type": evt_type,
                "data": event.get("data") if isinstance(event.get("data"), dict) else {},
            }
            ts = event.get("timestamp")
            if ts:
                out["timestamp"] = ts
            user_id = event.get("user_id")
            try:
                if user_id is not None:
                    await manager.send_personal_message(out, int(user_id))
                else:
                    await manager.broadcast(out)
            except Exception as e:
                logger.debug("bridge forward failed: %s", e)
    except asyncio.CancelledError:
        raise
    except Exception as e:
        logger.error("Redis WebSocket bridge loop error: %s", e)
    finally:
        try:
            await pubsub.unsubscribe("websocket_events")
            await pubsub.close()
        except Exception:
            pass
        try:
            await client.aclose()
        except Exception:
            pass


def start_redis_websocket_bridge() -> None:
    """Запуск фоновой задачи (один раз на процесс)."""
    global _bridge_task
    if _bridge_task is not None and not _bridge_task.done():
        return
    try:
        loop = asyncio.get_running_loop()
    except RuntimeError:
        return
    _bridge_task = loop.create_task(_redis_listen_loop(), name="redis_websocket_bridge")


async def stop_redis_websocket_bridge() -> None:
    global _bridge_task
    if _bridge_task is None or _bridge_task.done():
        _bridge_task = None
        return
    _bridge_task.cancel()
    try:
        await _bridge_task
    except asyncio.CancelledError:
        pass
    _bridge_task = None
