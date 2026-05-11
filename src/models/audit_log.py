"""AuditLog model."""
from sqlalchemy import Column, Integer, String, Text, Boolean, TIMESTAMP, ForeignKey
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from src.db.json_type import JsonData

from src.db.database import Base
from src.models.enums import AuditAction

class AuditLog(Base):
    __tablename__ = "audit_logs"
    
    id = Column(Integer, primary_key=True, index=True)
    
    # Тип события
    event_type = Column(String(50), nullable=False, index=True)
    event_category = Column(String(50), nullable=False, index=True)
    
    # Актор
    actor_user_id = Column(Integer, ForeignKey("users.id"), index=True)
    actor_email = Column(String(255))
    actor_role = Column(String(20))
    actor_ip_address = Column(String(45))
    
    # Цель действия
    target_type = Column(String(50), index=True)
    target_id = Column(Integer, index=True)
    target_email = Column(String(255))
    target_name = Column(String(255))
    
    # Изменения
    changes = Column(JsonData)
    
    # Дополнительные данные
    model_metadata = Column("metadata", JsonData)
    
    # Результат
    success = Column(Boolean, default=True, index=True)
    error_message = Column(Text)
    
    # Метаданные
    timestamp = Column(TIMESTAMP, nullable=False, server_default=func.now(), index=True)
    
    # Relationships
    actor_user = relationship("User", foreign_keys=[actor_user_id])
    
    def __repr__(self):
        return f"<AuditLog(id={self.id}, event_type='{self.event_type}', timestamp={self.timestamp})>"

