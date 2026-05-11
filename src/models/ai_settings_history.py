"""AiSettingsHistory model."""
from sqlalchemy import Column, Integer, String, Text, TIMESTAMP, ForeignKey
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from src.db.json_type import JsonData

from src.db.database import Base

class AiSettingsHistory(Base):
    __tablename__ = "ai_settings_history"
    
    id = Column(Integer, primary_key=True, index=True)
    
    # Связь с настройками
    ai_settings_id = Column(Integer, ForeignKey("ai_settings.id", ondelete="CASCADE"), nullable=False, index=True)
    category = Column(String(50), nullable=False, index=True)
    
    # Версия настроек
    version = Column(Integer, nullable=False, index=True)
    
    # Настройки (снимок)
    settings = Column(JsonData, nullable=False)
    
    # Кто и когда изменил
    changed_by = Column(Integer, ForeignKey("users.id"), index=True)
    changed_at = Column(TIMESTAMP, nullable=False, server_default=func.now(), index=True)
    
    # Комментарий к изменению
    change_reason = Column(Text)
    
    # Метаданные
    model_metadata = Column("metadata", JsonData)
    
    # Relationships
    ai_settings = relationship("AiSettings", back_populates="history")
    changed_by_user = relationship("User", foreign_keys=[changed_by])
    
    def __repr__(self):
        return f"<AiSettingsHistory(id={self.id}, ai_settings_id={self.ai_settings_id}, version={self.version})>"

