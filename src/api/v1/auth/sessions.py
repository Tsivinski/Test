"""User sessions management routes."""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from datetime import datetime
from typing import List

from src.db.database import get_db
from src.models import User, UserSession
from src.api.dependencies.auth import get_current_user
from pydantic import BaseModel

router = APIRouter(prefix="/sessions", tags=["sessions"])


class SessionResponse(BaseModel):
    """Схема ответа с информацией о сессии."""
    id: int
    session_id: str
    device_info: dict = None
    ip_address: str = None
    user_agent: str = None
    is_active: bool
    last_activity_at: datetime
    expires_at: datetime
    created_at: datetime
    
    class Config:
        from_attributes = True


@router.get("", response_model=List[SessionResponse])
async def get_sessions(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Получение списка активных сессий пользователя.
    
    Args:
        current_user: Текущий пользователь
        db: Database session
        
    Returns:
        Список активных сессий
    """
    sessions = db.query(UserSession).filter(
        UserSession.user_id == current_user.id,
        UserSession.is_active == True,
        UserSession.expires_at > datetime.utcnow()
    ).order_by(UserSession.last_activity_at.desc()).all()
    
    return sessions


@router.delete("/{session_id}")
async def revoke_session(
    session_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Отзыв конкретной сессии.
    
    Args:
        session_id: ID сессии для отзыва
        current_user: Текущий пользователь
        db: Database session
        
    Returns:
        Сообщение об успешном отзыве
    """
    session = db.query(UserSession).filter(
        UserSession.id == session_id,
        UserSession.user_id == current_user.id
    ).first()
    
    if not session:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Session not found"
        )
    
    session.is_active = False
    session.closed_at = datetime.utcnow()
    session.closed_reason = "user_revoked"
    db.commit()
    
    return {"message": "Session revoked successfully"}


@router.post("/logout-all")
async def logout_all(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Выход со всех устройств (отзыв всех сессий).
    
    Args:
        current_user: Текущий пользователь
        db: Database session
        
    Returns:
        Сообщение об успешном выходе
    """
    sessions = db.query(UserSession).filter(
        UserSession.user_id == current_user.id,
        UserSession.is_active == True
    ).all()
    
    for session in sessions:
        session.is_active = False
        session.closed_at = datetime.utcnow()
        session.closed_reason = "logout_all"
    
    # Отзыв всех refresh tokens
    from src.models import RefreshToken
    refresh_tokens = db.query(RefreshToken).filter(
        RefreshToken.user_id == current_user.id,
        RefreshToken.is_revoked == False
    ).all()
    
    for token in refresh_tokens:
        token.is_revoked = True
        token.revoked_at = datetime.utcnow()
    
    db.commit()
    
    return {"message": "Logged out from all devices successfully"}

