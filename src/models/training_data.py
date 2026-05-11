"""TrainingData model."""
from sqlalchemy import Column, Integer, String, Text, Boolean, TIMESTAMP, ForeignKey, Numeric, CheckConstraint
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from src.db.json_type import JsonData

from src.db.database import Base
from src.models.enums import DocumentLabelType

class TrainingData(Base):
    __tablename__ = "training_data"
    
    id = Column(Integer, primary_key=True, index=True)
    
    # Связи
    document_id = Column(Integer, ForeignKey("documents.id", ondelete="CASCADE"), nullable=False, index=True)
    label_id = Column(Integer, ForeignKey("document_labels.id", ondelete="SET NULL"), index=True)
    
    # Данные для обучения
    features = Column(JsonData, nullable=False)
    image_path = Column(Text, nullable=False)
    metadata_features = Column(JsonData)
    
    # Разметка
    label = Column(String(20), nullable=False, index=True)
    label_source = Column(String(20), nullable=False, index=True)
    
    # Качество данных
    quality_score = Column(Numeric(5, 4), index=True)
    is_verified = Column(Boolean, default=False, index=True)
    verified_by = Column(Integer, ForeignKey("users.id"), index=True)
    verified_at = Column(TIMESTAMP)
    
    # Использование в обучении
    used_in_training = Column(Boolean, default=False, index=True)
    training_runs = Column(Integer, default=0)
    last_used_in_training_at = Column(TIMESTAMP)
    used_in_model_versions = Column(JsonData, default=list)
    
    # Метаданные
    created_at = Column(TIMESTAMP, nullable=False, server_default=func.now(), index=True)
    updated_at = Column(TIMESTAMP, nullable=False, server_default=func.now(), onupdate=func.now())
    
    # Constraints
    __table_args__ = (
        CheckConstraint(
            "label IN ('original', 'fake', 'unknown')",
            name="training_data_label_check"
        ),
        CheckConstraint(
            "label_source IN ('manual', 'auto', 'corrected')",
            name="training_data_label_source_check"
        ),
        CheckConstraint(
            "quality_score IS NULL OR (quality_score >= 0.0 AND quality_score <= 1.0)",
            name="training_data_quality_score_check"
        ),
    )
    
    # Relationships
    document = relationship("Document", back_populates="training_data")
    document_label = relationship("DocumentLabel", foreign_keys=[label_id])
    verified_by_user = relationship("User", foreign_keys=[verified_by])
    
    def __repr__(self):
        return f"<TrainingData(id={self.id}, document_id={self.document_id}, label='{self.label}')>"

