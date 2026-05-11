"""RefreshToken model."""
from sqlalchemy import Column, Integer, String, Boolean, TIMESTAMP, ForeignKey, Text
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from src.db.json_type import JsonData

from src.db.database import Base

class RefreshToken(Base):
    __tablename__ = "refresh_tokens"
    
    id = Column(Integer, primary_key=True, index=True)
    
    # Связи
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    
    # Токен
    token_id = Column(String(50), unique=True, nullable=False, index=True)
    token_hash = Column(String(64), nullable=False, unique=True, index=True)
    
    # Метаданные токена
    device_info = Column(JsonData)
    ip_address = Column(String(45))
    user_agent = Column(Text)
    
    # Срок действия
    expires_at = Column(TIMESTAMP, nullable=False, index=True)
    
    # Статус
    is_revoked = Column(Boolean, default=False, index=True)
    revoked_at = Column(TIMESTAMP)
    revoked_reason = Column(Text)
    
    # Метаданные
    created_at = Column(TIMESTAMP, nullable=False, server_default=func.now())
    last_used_at = Column(TIMESTAMP)
    
    # Relationships
    user = relationship("User", back_populates="refresh_tokens")
    
    def __repr__(self):
        return f"<RefreshToken(id={self.id}, user_id={self.user_id}, is_revoked={self.is_revoked})>"

