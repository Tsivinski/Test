"""DocumentLabel model."""
from sqlalchemy import Column, Integer, String, Text, Boolean, TIMESTAMP, ForeignKey, CheckConstraint
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from src.db.json_type import JsonData

from src.db.database import Base
from src.models.enums import DocumentLabelType

class DocumentLabel(Base):
    __tablename__ = "document_labels"
    
    id = Column(Integer, primary_key=True, index=True)
    
    # Связи
    document_id = Column(Integer, ForeignKey("documents.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    
    # Разметка
    label = Column(String(20), nullable=False, index=True)
    confidence = Column(Integer)
    
    # Исправленные данные
    corrected_data = Column(JsonData)
    
    # Комментарий
    feedback = Column(Text)
    notes = Column(Text)
    
    # Метаданные
    created_at = Column(TIMESTAMP, nullable=False, server_default=func.now(), index=True)
    updated_at = Column(TIMESTAMP, nullable=False, server_default=func.now(), onupdate=func.now())
    is_current = Column(Boolean, default=True, index=True)
    
    # Constraints
    __table_args__ = (
        CheckConstraint(
            "label IN ('original', 'fake', 'unknown')",
            name="document_labels_label_check"
        ),
        CheckConstraint(
            "confidence IS NULL OR (confidence >= 0 AND confidence <= 100)",
            name="document_labels_confidence_check"
        ),
    )
    
    # Relationships
    document = relationship("Document", back_populates="labels")
    user = relationship("User")
    
    def __repr__(self):
        return f"<DocumentLabel(id={self.id}, document_id={self.document_id}, label='{self.label}')>"

