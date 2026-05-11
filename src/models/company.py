"""Company model."""
from sqlalchemy import Column, Integer, String, Text, Boolean, TIMESTAMP, ForeignKey
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from src.db.json_type import JsonData

from src.db.database import Base

class Company(Base):
    __tablename__ = "companies"
    
    id = Column(Integer, primary_key=True, index=True)
    
    # Основная информация
    name = Column(String(255), nullable=False, unique=True, index=True)
    description = Column(Text)
    
    # Контактная информация
    contact_email = Column(String(255))
    contact_phone = Column(String(50))
    website = Column(String(255))
    
    # Адрес
    address = Column(Text)
    city = Column(String(100))
    country = Column(String(100))
    
    # Идентификаторы
    inn = Column(String(20), index=True)
    ogrn = Column(String(20))
    
    # Настройки компании
    settings = Column(JsonData, default={
        "max_documents": None,
        "max_users": None,
        "features": {
            "batch_processing": False,
            "api_access": False
        }
    })
    
    # Метаданные
    created_at = Column(TIMESTAMP, nullable=False, server_default=func.now())
    updated_at = Column(TIMESTAMP, nullable=False, server_default=func.now(), onupdate=func.now())
    is_active = Column(Boolean, default=True, index=True)
    
    # Создатель компании
    created_by = Column(Integer, ForeignKey("users.id"))
    
    # Relationships
    users = relationship(
        "User",
        back_populates="company",
        cascade="all, delete-orphan",
        foreign_keys="User.company_id",
    )
    documents = relationship("Document", back_populates="company")
    created_by_user = relationship("User", foreign_keys=[created_by])
    
    def __repr__(self):
        return f"<Company(id={self.id}, name='{self.name}')>"

