"""Notification model."""
from sqlalchemy import Column, Integer, String, Text, Boolean, TIMESTAMP, ForeignKey
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from src.db.json_type import JsonData

from src.db.database import Base
from src.models.enums import NotificationType

class Notification(Base):
    __tablename__ = "notifications"
    
    id = Column(Integer, primary_key=True, index=True)
    
    # Связи
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    
    # Тип уведомления
    notification_type = Column(String(50), nullable=False, index=True)
    category = Column(String(50), index=True)
    
    # Заголовок и сообщение
    title = Column(String(255), nullable=False)
    message = Column(Text, nullable=False)
    
    # Связанные данные
    related_document_id = Column(Integer, ForeignKey("documents.id", ondelete="SET NULL"))
    related_batch_job_id = Column(Integer, ForeignKey("batch_jobs.id", ondelete="SET NULL"))
    related_data = Column(JsonData)
    
    # Статус
    is_read = Column(Boolean, default=False, index=True)
    read_at = Column(TIMESTAMP)
    
    # Приоритет
    priority = Column(String(20), default="normal", index=True)
    
    # Каналы доставки
    sent_via = Column(JsonData, default={})
    
    # Метаданные
    created_at = Column(TIMESTAMP, nullable=False, server_default=func.now(), index=True)
    expires_at = Column(TIMESTAMP, index=True)
    
    # Действия
    actions = Column(JsonData)
    
    # Relationships
    user = relationship("User", back_populates="notifications")
    related_document = relationship("Document", back_populates="notifications")
    related_batch_job = relationship("BatchJob", back_populates="notifications")
    
    def __repr__(self):
        return f"<Notification(id={self.id}, user_id={self.user_id}, type='{self.notification_type}')>"

