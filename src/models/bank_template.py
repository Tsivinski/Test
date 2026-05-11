"""BankTemplate model."""
from sqlalchemy import Column, Integer, String, Boolean, TIMESTAMP, ForeignKey, Numeric, CheckConstraint
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from src.db.json_type import JsonData

from src.db.database import Base

class BankTemplate(Base):
    __tablename__ = "bank_templates"
    
    id = Column(Integer, primary_key=True, index=True)
    
    # Идентификация банка
    bank_name = Column(String(100), nullable=False, unique=True, index=True)
    bank_code = Column(String(50), index=True)
    bank_alias = Column(JsonData, default=list)
    
    # Шаблон
    template_data = Column(JsonData, nullable=False)
    template_version = Column(Integer, default=1)
    
    # Примеры
    sample_images = Column(JsonData)
    sample_pdfs = Column(JsonData)
    sample_count = Column(Integer, default=0)
    
    # Статистика использования
    usage_count = Column(Integer, default=0, index=True)
    last_used_at = Column(TIMESTAMP, index=True)
    success_rate = Column(Numeric(5, 4), index=True)
    match_confidence_avg = Column(Numeric(5, 4))
    
    # Адаптация к новым банкам
    examples_required = Column(Integer, default=10)
    examples_collected = Column(Integer, default=0)
    is_learning = Column(Boolean, default=False, index=True)
    learning_started_at = Column(TIMESTAMP)
    
    # Метаданные
    created_at = Column(TIMESTAMP, nullable=False, server_default=func.now())
    updated_at = Column(TIMESTAMP, nullable=False, server_default=func.now(), onupdate=func.now())
    created_by = Column(Integer, ForeignKey("users.id"))
    is_active = Column(Boolean, default=True, index=True)
    
    # Constraints
    __table_args__ = (
        CheckConstraint(
            "success_rate IS NULL OR (success_rate >= 0.0 AND success_rate <= 1.0)",
            name="bank_templates_success_rate_check"
        ),
        CheckConstraint(
            "match_confidence_avg IS NULL OR (match_confidence_avg >= 0.0 AND match_confidence_avg <= 1.0)",
            name="bank_templates_match_confidence_check"
        ),
    )
    
    # Relationships
    created_by_user = relationship("User", foreign_keys=[created_by])
    
    def __repr__(self):
        return f"<BankTemplate(id={self.id}, bank_name='{self.bank_name}')>"

