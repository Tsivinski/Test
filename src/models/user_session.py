"""UserSession model."""
from sqlalchemy import Column, Integer, String, Boolean, TIMESTAMP, ForeignKey, Text
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from src.db.json_type import JsonData

from src.db.database import Base

class UserSession(Base):
    __tablename__ = "user_sessions"
    
    id = Column(Integer, primary_key=True, index=True)
    
    # Связи
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    
    # Сессия
    session_id = Column(String(100), unique=True, nullable=False, index=True)
    device_info = Column(JsonData)
    ip_address = Column(String(45))
    user_agent = Column(Text)
    location = Column(JsonData)
    
    # Статус
    is_active = Column(Boolean, default=True, index=True)
    last_activity_at = Column(TIMESTAMP, nullable=False, server_default=func.now(), index=True)
    
    # Срок действия
    expires_at = Column(TIMESTAMP, nullable=False, index=True)
    
    # Метаданные
    created_at = Column(TIMESTAMP, nullable=False, server_default=func.now())
    closed_at = Column(TIMESTAMP)
    closed_reason = Column(String(50))
    
    # Relationships
    user = relationship("User", back_populates="user_sessions")
    
    def __repr__(self):
        return f"<UserSession(id={self.id}, user_id={self.user_id}, is_active={self.is_active})>"

