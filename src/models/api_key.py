"""ApiKey model."""
from sqlalchemy import Column, Integer, String, Text, Boolean, TIMESTAMP, ForeignKey
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from src.db.json_type import JsonData

from src.db.database import Base

class ApiKey(Base):
    __tablename__ = "api_keys"
    
    id = Column(Integer, primary_key=True, index=True)
    
    # Идентификатор ключа
    key_id = Column(String(50), unique=True, nullable=False, index=True)
    
    # Связи
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    
    # Ключ (хранится как хеш)
    key_hash = Column(String(64), nullable=False, unique=True, index=True)
    key_prefix = Column(String(20), nullable=False)
    
    # Метаданные ключа
    name = Column(String(255), nullable=False)
    description = Column(Text)
    
    # Права доступа
    permissions = Column(JsonData, default={})
    
    # Статус
    is_active = Column(Boolean, default=True, index=True)
    expires_at = Column(TIMESTAMP, index=True)
    
    # Использование
    last_used_at = Column(TIMESTAMP, index=True)
    usage_count = Column(Integer, default=0)
    last_used_ip = Column(String(45))
    
    # Метаданные
    created_at = Column(TIMESTAMP, nullable=False, server_default=func.now())
    updated_at = Column(TIMESTAMP, nullable=False, server_default=func.now(), onupdate=func.now())
    revoked_at = Column(TIMESTAMP)
    revoked_by = Column(Integer, ForeignKey("users.id"))
    
    # Relationships
    user = relationship("User", back_populates="api_keys", foreign_keys=[user_id])
    revoked_by_user = relationship("User", foreign_keys=[revoked_by])
    
    def __repr__(self):
        return f"<ApiKey(id={self.id}, key_id='{self.key_id}', is_active={self.is_active})>"

