"""Event publishing service for WebSocket notifications."""
import asyncio
import json
import logging
from typing import Optional
from datetime import datetime

try:
    import redis.asyncio as redis
    REDIS_AVAILABLE = True
except ImportError:
    REDIS_AVAILABLE = False

from src.core.config import settings

logger = logging.getLogger(__name__)


class EventPublisher:
    """Publishes events to Redis for WebSocket distribution."""

    def __init__(self):
        self.redis_client: Optional[redis.Redis] = None
        self.channel = "websocket_events"

    async def connect(self):
        """Connect to Redis."""
        if not REDIS_AVAILABLE:
            logger.warning("Redis not available, WebSocket events will not be published")
            return

        try:
            self.redis_client = redis.Redis(
                host=settings.REDIS_HOST,
                port=settings.REDIS_PORT,
                decode_responses=True
            )
            await self.redis_client.ping()
            logger.info("Connected to Redis for event publishing")
        except Exception as e:
            logger.error(f"Failed to connect to Redis: {e}")
            self.redis_client = None

    async def disconnect(self):
        """Disconnect from Redis."""
        if self.redis_client:
            await self.redis_client.close()
            self.redis_client = None

    async def publish_event(
        self,
        event_type: str,
        data: dict,
        user_id: Optional[int] = None
    ):
        """Publish an event to Redis."""
        if not self.redis_client:
            logger.debug(f"Event not published (no Redis): {event_type}")
            return

        event = {
            "type": event_type,
            "data": data,
            "user_id": user_id,
            "timestamp": datetime.utcnow().isoformat()
        }

        try:
            await self.redis_client.publish(
                self.channel,
                json.dumps(event)
            )
            logger.debug(f"Published event: {event_type} for user {user_id}")
        except Exception as e:
            logger.error(f"Failed to publish event: {e}")

    async def subscribe(self):
        """Subscribe to events (for WebSocket listener)."""
        if not self.redis_client:
            logger.warning("Cannot subscribe to events: Redis not available")
            return

        pubsub = self.redis_client.pubsub()
        await pubsub.subscribe(self.channel)
        return pubsub


# Global publisher instance
event_publisher = EventPublisher()


# Helper functions for common events
async def publish_document_uploaded(document_id: int, user_id: int, filename: str):
    """Publish document uploaded event."""
    await event_publisher.publish_event(
        "document_uploaded",
        {"document_id": document_id, "filename": filename},
        user_id=user_id
    )


async def publish_document_processing(document_id: int, user_id: int, progress: int):
    """Publish document processing progress event."""
    await event_publisher.publish_event(
        "document_processing",
        {"document_id": document_id, "progress": progress},
        user_id=user_id
    )


async def publish_document_processed(
    document_id: int,
    user_id: int,
    status: str,
    authenticity_score: Optional[float] = None
):
    """Publish document processed event."""
    await event_publisher.publish_event(
        "document_processed",
        {
            "document_id": document_id,
            "status": status,
            "authenticity_score": authenticity_score
        },
        user_id=user_id
    )


async def publish_document_error(document_id: int, user_id: int, error: str):
    """Publish document error event."""
    await event_publisher.publish_event(
        "document_error",
        {"document_id": document_id, "error": error},
        user_id=user_id
    )


async def publish_user_notification(user_id: int, title: str, message: str, level: str = "info"):
    """Publish user notification event."""
    await event_publisher.publish_event(
        "user_notification",
        {"title": title, "message": message, "level": level},
        user_id=user_id
    )


async def publish_model_updated(model_name: str, version: str):
    """Publish model updated event (broadcast to all admins)."""
    await event_publisher.publish_event(
        "model_updated",
        {"model_name": model_name, "version": version},
        user_id=None  # Broadcast to all
    )

