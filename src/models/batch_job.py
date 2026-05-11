"""BatchJob model."""
from sqlalchemy import Column, Integer, String, Numeric, TIMESTAMP, ForeignKey, Text
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from src.db.json_type import JsonData

from src.db.database import Base
from src.models.enums import BatchJobStatus

class BatchJob(Base):
    __tablename__ = "batch_jobs"
    
    id = Column(Integer, primary_key=True, index=True)
    
    # Идентификатор
    batch_id = Column(String(50), unique=True, nullable=False, index=True)
    
    # Связи
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    company_id = Column(Integer, ForeignKey("companies.id", ondelete="RESTRICT"), nullable=False, index=True)
    
    # Статус
    status = Column(String(20), nullable=False, default=BatchJobStatus.PENDING.value, index=True)
    
    # Прогресс
    total_files = Column(Integer, nullable=False, default=0)
    processed_files = Column(Integer, default=0)
    completed_files = Column(Integer, default=0)
    failed_files = Column(Integer, default=0)
    progress = Column(Numeric(5, 4), default=0.0)
    
    # Файлы
    file_list = Column(JsonData, nullable=False)
    accepted_files = Column(Integer, default=0)
    rejected_files = Column(Integer, default=0)
    rejection_reasons = Column(JsonData)
    
    # Результаты
    results = Column(JsonData)
    
    # Время
    started_at = Column(TIMESTAMP)
    completed_at = Column(TIMESTAMP)
    estimated_time_seconds = Column(Integer)
    actual_time_seconds = Column(Integer)
    
    # Ошибки
    error_message = Column(Text)
    error_details = Column(JsonData)
    
    # Метаданные
    created_at = Column(TIMESTAMP, nullable=False, server_default=func.now(), index=True)
    updated_at = Column(TIMESTAMP, nullable=False, server_default=func.now(), onupdate=func.now())
    
    # Relationships
    user = relationship("User", back_populates="batch_jobs")
    company = relationship("Company")
    documents = relationship("Document", back_populates="batch_job")
    notifications = relationship("Notification", back_populates="related_batch_job")
    export_jobs = relationship("ExportJob", back_populates="source_batch_job")
    
    def __repr__(self):
        return f"<BatchJob(id={self.id}, batch_id='{self.batch_id}', status='{self.status}')>"

