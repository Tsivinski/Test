"""SystemSettingsHistory model."""
from sqlalchemy import Column, Integer, String, TIMESTAMP, ForeignKey, Text
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from src.db.json_type import JsonData

from src.db.database import Base

class SystemSettingsHistory(Base):
    __tablename__ = "system_settings_history"
    
    id = Column(Integer, primary_key=True, index=True)
    
    # Связь с настройками
    system_settings_id = Column(Integer, ForeignKey("system_settings.id", ondelete="CASCADE"), nullable=False, index=True)
    setting_key = Column(String(100), nullable=False, index=True)
    
    # Версия
    version = Column(Integer, nullable=False, index=True)
    
    # Значения (старое и новое)
    old_value = Column(JsonData)
    new_value = Column(JsonData, nullable=False)
    
    # Кто и когда изменил
    changed_by = Column(Integer, ForeignKey("users.id"), index=True)
    changed_at = Column(TIMESTAMP, nullable=False, server_default=func.now(), index=True)
    
    # Комментарий
    change_reason = Column(Text)
    
    # Метаданные
    model_metadata = Column("metadata", JsonData)
    
    # Relationships
    system_settings = relationship("SystemSettings", back_populates="history")
    changed_by_user = relationship("User", foreign_keys=[changed_by])
    
    def __repr__(self):
        return f"<SystemSettingsHistory(id={self.id}, system_settings_id={self.system_settings_id}, version={self.version})>"

