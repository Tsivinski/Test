"""AiSettings model."""
from sqlalchemy import Column, Integer, String, Boolean, TIMESTAMP, ForeignKey
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from src.db.json_type import JsonData

from src.db.database import Base

class AiSettings(Base):
    __tablename__ = "ai_settings"
    
    id = Column(Integer, primary_key=True, index=True)
    
    # Категория настроек
    category = Column(String(50), nullable=False, index=True)
    
    # Настройки
    settings = Column(JsonData, nullable=False)
    
    # Метаданные
    created_at = Column(TIMESTAMP, nullable=False, server_default=func.now())
    updated_at = Column(TIMESTAMP, nullable=False, server_default=func.now(), onupdate=func.now())
    updated_by = Column(Integer, ForeignKey("users.id"))
    
    # Версионирование
    version = Column(Integer, default=1)
    is_active = Column(Boolean, default=True, index=True)
    
    # Relationships
    history = relationship("AiSettingsHistory", back_populates="ai_settings", cascade="all, delete-orphan")
    updated_by_user = relationship("User", foreign_keys=[updated_by])
    
    def __repr__(self):
        return f"<AiSettings(id={self.id}, category='{self.category}')>"

