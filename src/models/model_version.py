"""ModelVersion model."""
from sqlalchemy import Column, Integer, String, Text, BigInteger, Boolean, TIMESTAMP, ForeignKey, Numeric, CheckConstraint
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from src.db.json_type import JsonData

from src.db.database import Base
from src.models.enums import ModelStatus, ModelType

class ModelVersion(Base):
    __tablename__ = "model_versions"
    
    id = Column(Integer, primary_key=True, index=True)
    
    # Идентификация модели
    model_name = Column(String(100), nullable=False, index=True)
    version = Column(String(50), nullable=False, index=True)
    model_type = Column(String(50), nullable=False)
    
    # Файлы модели
    model_path = Column(Text, nullable=False)
    model_size_bytes = Column(BigInteger)
    model_hash = Column(String(64))
    
    # Метаданные модели ("metadata" зарезервировано в SQLAlchemy Declarative API)
    model_metadata = Column("metadata", JsonData, default={})
    
    # Метрики качества
    accuracy = Column(Numeric(5, 4))
    precision = Column(Numeric(5, 4))
    recall = Column(Numeric(5, 4))
    f1_score = Column(Numeric(5, 4))
    validation_accuracy = Column(Numeric(5, 4))
    test_accuracy = Column(Numeric(5, 4))
    
    # Статус
    status = Column(String(20), nullable=False, default=ModelStatus.TRAINING.value, index=True)
    is_production = Column(Boolean, default=False, index=True)
    is_active = Column(Boolean, default=False, index=True)
    
    # A/B тестирование
    ab_test_enabled = Column(Boolean, default=False)
    ab_test_started_at = Column(TIMESTAMP)
    ab_test_ends_at = Column(TIMESTAMP)
    ab_test_traffic_percentage = Column(Integer)
    
    # Связи
    trained_by = Column(Integer, ForeignKey("users.id"))
    parent_version_id = Column(Integer, ForeignKey("model_versions.id"))
    
    # Метаданные
    created_at = Column(TIMESTAMP, nullable=False, server_default=func.now(), index=True)
    activated_at = Column(TIMESTAMP)
    deprecated_at = Column(TIMESTAMP)
    
    # Constraints
    __table_args__ = (
        CheckConstraint(
            "status IN ('training', 'testing', 'active', 'deprecated', 'archived')",
            name="model_versions_status_check"
        ),
        CheckConstraint(
            "ab_test_traffic_percentage IS NULL OR (ab_test_traffic_percentage >= 0 AND ab_test_traffic_percentage <= 100)",
            name="model_versions_ab_test_traffic_check"
        ),
    )
    
    # Relationships
    parent_version = relationship("ModelVersion", remote_side=[id])
    trained_by_user = relationship("User", foreign_keys=[trained_by])
    
    def __repr__(self):
        return f"<ModelVersion(id={self.id}, model_name='{self.model_name}', version='{self.version}')>"

