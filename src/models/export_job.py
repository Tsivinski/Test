"""ExportJob model."""
from sqlalchemy import Column, Integer, String, BigInteger, TIMESTAMP, ForeignKey, Text, CheckConstraint
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from src.db.json_type import JsonData

from src.db.database import Base
from src.models.enums import ExportFormat, ExportJobStatus

class ExportJob(Base):
    __tablename__ = "export_jobs"
    
    id = Column(Integer, primary_key=True, index=True)
    
    # Идентификатор
    export_id = Column(String(50), unique=True, nullable=False, index=True)
    
    # Связи
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    company_id = Column(Integer, ForeignKey("companies.id", ondelete="SET NULL"))
    
    # Тип экспорта
    export_type = Column(String(50), nullable=False, index=True)
    export_format = Column(String(20), nullable=False, index=True)
    
    # Что экспортируется
    source_type = Column(String(50), nullable=False, index=True)
    source_id = Column(Integer, index=True)
    source_document_id = Column(Integer, ForeignKey("documents.id", ondelete="SET NULL"))
    source_batch_job_id = Column(Integer, ForeignKey("batch_jobs.id", ondelete="SET NULL"))
    filters = Column(JsonData)
    
    # Статус
    status = Column(String(20), nullable=False, default=ExportJobStatus.PENDING.value, index=True)
    
    # Файл результата
    file_path = Column(Text)
    file_size = Column(BigInteger)
    file_hash = Column(String(64))
    
    # Ошибки
    error_message = Column(Text)
    error_details = Column(JsonData)
    
    # Метаданные
    created_at = Column(TIMESTAMP, nullable=False, server_default=func.now(), index=True)
    completed_at = Column(TIMESTAMP)
    expires_at = Column(TIMESTAMP, index=True)
    download_count = Column(Integer, default=0)
    last_downloaded_at = Column(TIMESTAMP)
    
    # Constraints
    __table_args__ = (
        CheckConstraint(
            "export_format IN ('pdf', 'excel', 'json', 'csv')",
            name="export_jobs_export_format_check"
        ),
        CheckConstraint(
            "(source_type = 'document' AND source_document_id IS NOT NULL AND source_batch_job_id IS NULL) OR "
            "(source_type = 'batch_job' AND source_batch_job_id IS NOT NULL AND source_document_id IS NULL) OR "
            "(source_type IN ('user_stats', 'company_stats') AND source_document_id IS NULL AND source_batch_job_id IS NULL)",
            name="export_jobs_source_consistency_check"
        ),
    )
    
    # Relationships
    user = relationship("User", back_populates="export_jobs")
    company = relationship("Company")
    source_document = relationship("Document", back_populates="export_jobs")
    source_batch_job = relationship("BatchJob", back_populates="export_jobs")
    
    def __repr__(self):
        return f"<ExportJob(id={self.id}, export_id='{self.export_id}', status='{self.status}')>"

