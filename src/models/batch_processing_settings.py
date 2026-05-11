"""BatchProcessingSettings model."""
from sqlalchemy import Column, Integer, String, Boolean, TIMESTAMP, ForeignKey, CheckConstraint
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from src.db.json_type import JsonData

from src.db.database import Base

class BatchProcessingSettings(Base):
    __tablename__ = "batch_processing_settings"
    
    id = Column(Integer, primary_key=True, index=True)
    
    # Основные настройки
    enabled = Column(Boolean, default=True, index=True)
    allowed_roles = Column(JsonData, nullable=False, default=[])
    
    # Лимиты
    max_files_per_batch = Column(Integer, default=50)
    max_batch_size_mb = Column(Integer, default=500)
    
    # Rate limits для batch
    rate_limits = Column(JsonData, nullable=False, default={})
    
    # Сообщение для обычных пользователей
    user_message = Column(JsonData, nullable=False, default={})
    
    # Приоритет обработки
    default_priority = Column(String(20), default="low")
    
    # Метаданные
    updated_at = Column(TIMESTAMP, nullable=False, server_default=func.now(), onupdate=func.now())
    updated_by = Column(Integer, ForeignKey("users.id"))
    
    # Constraints
    __table_args__ = (
        CheckConstraint(
            "max_files_per_batch > 0",
            name="batch_processing_settings_max_files_check"
        ),
        CheckConstraint(
            "max_batch_size_mb > 0",
            name="batch_processing_settings_max_batch_size_check"
        ),
        CheckConstraint(
            "default_priority IN ('high', 'normal', 'low')",
            name="batch_processing_settings_default_priority_check"
        ),
        CheckConstraint(
            "id = 1",
            name="batch_processing_settings_single_row"
        ),
    )
    
    # Relationships
    updated_by_user = relationship("User", foreign_keys=[updated_by])
    
    def __repr__(self):
        return f"<BatchProcessingSettings(id={self.id}, enabled={self.enabled})>"

