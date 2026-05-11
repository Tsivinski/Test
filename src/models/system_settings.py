"""SystemSettings model."""
from sqlalchemy import Column, Integer, String, Text, TIMESTAMP, ForeignKey
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from src.db.json_type import JsonData

from src.db.database import Base

class SystemSettings(Base):
    __tablename__ = "system_settings"
    
    id = Column(Integer, primary_key=True, index=True)
    
    # Ключ настройки
    setting_key = Column(String(100), nullable=False, unique=True, index=True)
    
    # Значение настройки
    setting_value = Column(JsonData, nullable=False)
    
    # Тип настройки
    setting_type = Column(String(50), nullable=False)
    
    # Описание
    description = Column(Text)
    
    # Категория
    category = Column(String(50), index=True)
    
    # Метаданные
    updated_at = Column(TIMESTAMP, nullable=False, server_default=func.now(), onupdate=func.now())
    updated_by = Column(Integer, ForeignKey("users.id"))
    
    # Версионирование
    version = Column(Integer, default=1)
    
    # Relationships
    history = relationship("SystemSettingsHistory", back_populates="system_settings", cascade="all, delete-orphan")
    updated_by_user = relationship("User", foreign_keys=[updated_by])
    
    def __repr__(self):
        return f"<SystemSettings(id={self.id}, setting_key='{self.setting_key}')>"

