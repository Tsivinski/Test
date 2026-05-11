"""SystemLog model."""
from sqlalchemy import Column, BigInteger, Integer, String, Text, TIMESTAMP, ForeignKey
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from src.db.json_type import JsonData

from src.db.database import Base
from src.models.enums import LogLevel

class SystemLog(Base):
    __tablename__ = "system_logs"
    
    id = Column(BigInteger, primary_key=True, index=True)
    
    # Уровень и категория
    level = Column(String(20), nullable=False, index=True)
    logger = Column(String(255), nullable=False, index=True)
    category = Column(String(50), index=True)
    
    # Сообщение
    message = Column(Text, nullable=False)
    
    # Контекст
    correlation_id = Column(String(50), index=True)
    user_id = Column(Integer, ForeignKey("users.id"), index=True)
    company_id = Column(Integer, ForeignKey("companies.id"), index=True)
    document_id = Column(Integer, ForeignKey("documents.id"), index=True)
    
    # Дополнительные данные
    context = Column(JsonData)
    
    # Ошибки
    error_type = Column(String(100))
    error_message = Column(Text)
    stack_trace = Column(Text)
    
    # Метаданные
    timestamp = Column(TIMESTAMP, nullable=False, server_default=func.now(), index=True)
    ip_address = Column(String(45))
    user_agent = Column(Text)
    
    # Relationships
    user = relationship("User")
    company = relationship("Company")
    document = relationship("Document")
    
    def __repr__(self):
        return f"<SystemLog(id={self.id}, level='{self.level}', logger='{self.logger}')>"

