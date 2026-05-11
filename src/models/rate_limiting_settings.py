"""RateLimitingSettings model."""
from sqlalchemy import Column, Integer, String, TIMESTAMP, ForeignKey, CheckConstraint
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func

from src.db.database import Base

class RateLimitingSettings(Base):
    __tablename__ = "rate_limiting_settings"
    
    id = Column(Integer, primary_key=True, index=True)
    
    # Роль и операция
    role = Column(String(20), nullable=False, index=True)
    operation = Column(String(50), nullable=False, index=True)
    
    # Лимиты
    limit_value = Column(Integer, nullable=False)
    window_seconds = Column(Integer, nullable=False)
    
    # Метаданные
    updated_at = Column(TIMESTAMP, nullable=False, server_default=func.now(), onupdate=func.now())
    updated_by = Column(Integer, ForeignKey("users.id"))
    
    # Constraints
    __table_args__ = (
        CheckConstraint(
            "role IN ('user', 'vip', 'admin')",
            name="rate_limiting_settings_role_check"
        ),
        CheckConstraint(
            "limit_value > 0",
            name="rate_limiting_settings_limit_value_check"
        ),
        CheckConstraint(
            "window_seconds > 0",
            name="rate_limiting_settings_window_seconds_check"
        ),
    )
    
    # Relationships
    updated_by_user = relationship("User", foreign_keys=[updated_by])
    
    def __repr__(self):
        return f"<RateLimitingSettings(id={self.id}, role='{self.role}', operation='{self.operation}')>"

