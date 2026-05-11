"""User model."""
from sqlalchemy import (
    Column, Integer, String, BigInteger, Boolean, Text, 
    TIMESTAMP, ForeignKey, CheckConstraint
)
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from src.db.json_type import JsonData

from src.db.database import Base
from src.models.enums import UserRole

class User(Base):
    __tablename__ = "users"
    
    id = Column(Integer, primary_key=True, index=True)
    
    # Веб-аккаунт
    email = Column(String(255), unique=True, index=True)
    password_hash = Column(String(255))
    email_verified = Column(Boolean, default=False)
    email_verification_token = Column(String(255))
    email_verification_expires_at = Column(TIMESTAMP)
    
    # Telegram аккаунт
    telegram_id = Column(BigInteger, unique=True, index=True)
    telegram_username = Column(String(255))
    telegram_first_name = Column(String(255))
    telegram_last_name = Column(String(255))
    
    # Общие данные
    first_name = Column(String(255))
    last_name = Column(String(255))
    phone = Column(String(50))
    
    # Связи
    company_id = Column(Integer, ForeignKey("companies.id", ondelete="RESTRICT"), nullable=False, index=True)
    
    # Роли и права
    role = Column(String(20), nullable=False, default=UserRole.USER.value, index=True)
    is_active = Column(Boolean, default=True, index=True)
    is_blocked = Column(Boolean, default=False)
    blocked_reason = Column(Text)
    blocked_at = Column(TIMESTAMP)
    blocked_by = Column(Integer, ForeignKey("users.id"))
    
    # Настройки уведомлений
    notification_settings = Column(JsonData, default={
        "email_notifications": True,
        "telegram_notifications": True,
        "web_notifications": True,
        "notification_types": {
            "document_processed": True,
            "document_failed": True,
            "batch_completed": True,
            "system_alerts": False
        }
    })
    
    # Метаданные
    created_at = Column(TIMESTAMP, nullable=False, server_default=func.now(), index=True)
    updated_at = Column(TIMESTAMP, nullable=False, server_default=func.now(), onupdate=func.now())
    last_login_at = Column(TIMESTAMP)
    last_login_ip = Column(String(45))
    login_count = Column(Integer, default=0)
    
    # Constraints
    __table_args__ = (
        CheckConstraint(
            "email IS NOT NULL OR telegram_id IS NOT NULL",
            name="users_email_or_telegram_check"
        ),
    )
    
    # Relationships
    company = relationship("Company", back_populates="users", foreign_keys=[company_id])
    documents = relationship("Document", back_populates="user", cascade="all, delete-orphan")
    api_keys = relationship(
        "ApiKey",
        back_populates="user",
        cascade="all, delete-orphan",
        foreign_keys="ApiKey.user_id",
    )
    refresh_tokens = relationship("RefreshToken", back_populates="user", cascade="all, delete-orphan")
    user_sessions = relationship("UserSession", back_populates="user", cascade="all, delete-orphan")
    batch_jobs = relationship("BatchJob", back_populates="user", cascade="all, delete-orphan")
    notifications = relationship("Notification", back_populates="user", cascade="all, delete-orphan")
    export_jobs = relationship("ExportJob", back_populates="user", cascade="all, delete-orphan")
    
    def __repr__(self):
        return f"<User(id={self.id}, email='{self.email}', role='{self.role}')>"

