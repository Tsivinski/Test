"""WebSocket routes for real-time updates."""
import logging
from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Depends, Query
from sqlalchemy.orm import Session

from src.db.database import get_db
from src.models import User
from src.utils.jwt import decode_token
from src.services.websocket_service import manager

logger = logging.getLogger(__name__)

router = APIRouter(tags=["websocket"])


@router.websocket("/ws")
async def websocket_endpoint(
    websocket: WebSocket,
    token: str = Query(..., description="JWT access token"),
    db: Session = Depends(get_db)
):
    """
    WebSocket endpoint for real-time updates.
    
    Usage:
    ws://localhost:8000/ws?token=your_jwt_token
    
    Events sent to client:
    - document_uploaded: New document uploaded
    - document_processing: Document processing progress
    - document_processed: Document processing completed
    - document_error: Error processing document
    - user_notification: General notification
    - model_updated: ML model updated (admins only)
    """
    user = None
    
    try:
        # Authenticate user from token
        payload = decode_token(token)
        if not payload or "user_id" not in payload:
            await websocket.close(code=1008, reason="Invalid token")
            return
        
        user = db.query(User).filter(User.id == payload["user_id"]).first()
        if not user:
            await websocket.close(code=1008, reason="User not found")
            return
        
        # Connect WebSocket
        await manager.connect(websocket, user.id)
        
        display = (
            f"{user.first_name or ''} {user.last_name or ''}".strip()
            or (user.email or "")
            or str(user.id)
        )

        # Send welcome message
        await manager.send_personal_message(
            {
                "type": "connected",
                "data": {
                    "message": "WebSocket connected successfully",
                    "user_id": user.id,
                    "user_name": display,
                }
            },
            user.id
        )
        
        # Keep connection alive and listen for messages
        while True:
            # Wait for messages from client (if any)
            data = await websocket.receive_text()
            logger.debug(f"Received from user {user.id}: {data}")
            
            # Echo back (or handle client messages as needed)
            await manager.send_personal_message(
                {
                    "type": "echo",
                    "data": {"message": f"Server received: {data}"}
                },
                user.id
            )
    
    except WebSocketDisconnect:
        if user:
            manager.disconnect(websocket, user.id)
            logger.info(f"WebSocket disconnected for user {user.id}")
    
    except Exception as e:
        logger.error(f"WebSocket error: {e}")
        if user:
            manager.disconnect(websocket, user.id)
        try:
            await websocket.close(code=1011, reason=str(e))
        except:
            pass

