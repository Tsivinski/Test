"""Document model."""
from sqlalchemy import (
    Column, Integer, String, BigInteger, Text, TIMESTAMP,
    ForeignKey, Numeric, Date, Time, CheckConstraint
)
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from src.db.json_type import JsonData

from src.db.database import Base
from src.models.enums import ProcessingStatus, AuthenticityStatus

class Document(Base):
    __tablename__ = "documents"
    
    id = Column(Integer, primary_key=True, index=True)
    
    # Идентификаторы
    document_id = Column(String(50), unique=True, nullable=False, index=True)
    
    # Связи
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    company_id = Column(Integer, ForeignKey("companies.id", ondelete="RESTRICT"), nullable=False, index=True)
    
    # Файл
    filename = Column(String(255), nullable=False)
    original_filename = Column(String(255), nullable=False)
    file_path = Column(Text, nullable=False)
    file_size = Column(BigInteger, nullable=False)
    file_hash = Column(String(64), index=True)
    # Перцептивный хеш первой страницы (dh1:...), дубликаты при другом file_hash
    content_phash = Column(String(40), index=True)
    mime_type = Column(String(100), default="application/pdf")
    
    # Статус обработки
    status = Column(String(20), nullable=False, default=ProcessingStatus.PENDING.value, index=True)
    processing_started_at = Column(TIMESTAMP)
    processing_completed_at = Column(TIMESTAMP)
    processing_time_ms = Column(Integer)
    error_message = Column(Text)
    error_details = Column(JsonData)
    
    # Результаты анализа
    authenticity_status = Column(String(20), index=True)
    authenticity_score = Column(Numeric(5, 4))
    authenticity_confidence = Column(Numeric(5, 4))
    authenticity_details = Column(JsonData)
    
    # Извлеченные данные (основные поля)
    extracted_amount = Column(Numeric(15, 2))
    extracted_currency = Column(String(10), default="RUB")
    extracted_date = Column(Date, index=True)
    extracted_time = Column(Time)
    extracted_bank = Column(String(100), index=True)
    extracted_recipient = Column(String(255))
    extracted_sender = Column(String(255))
    extracted_payment_status = Column(String(50))
    extracted_transaction_id = Column(String(100))
    
    # Полные результаты анализа (JsonData)
    metadata_analysis = Column(JsonData)
    visual_analysis = Column(JsonData)
    extracted_data = Column(JsonData)
    extraction_summary = Column(JsonData)
    explainability_data = Column(JsonData)
    learning_feedback = Column(JsonData)
    
    # OCR результаты
    ocr_results = Column(JsonData)
    ocr_text = Column(Text)
    ocr_confidence = Column(Numeric(5, 4))
    ocr_engine_used = Column(String(50))
    
    # Пути к файлам
    thumbnail_path = Column(Text)
    image_path = Column(Text)
    heatmap_path = Column(Text)
    attention_map_path = Column(Text)
    
    # Источник загрузки
    upload_source = Column(String(20))
    batch_job_id = Column(Integer, ForeignKey("batch_jobs.id"))
    
    # Метаданные
    created_at = Column(TIMESTAMP, nullable=False, server_default=func.now(), index=True)
    updated_at = Column(TIMESTAMP, nullable=False, server_default=func.now(), onupdate=func.now())
    
    # Constraints
    __table_args__ = (
        CheckConstraint(
            "(authenticity_status IS NULL AND authenticity_score IS NULL AND authenticity_details IS NULL) OR "
            "(authenticity_status IS NOT NULL AND authenticity_score IS NOT NULL)",
            name="documents_authenticity_check"
        ),
    )
    
    # Relationships
    user = relationship("User", back_populates="documents")
    company = relationship("Company", back_populates="documents")
    batch_job = relationship("BatchJob", back_populates="documents")
    labels = relationship("DocumentLabel", back_populates="document", cascade="all, delete-orphan")
    training_data = relationship("TrainingData", back_populates="document", cascade="all, delete-orphan")
    notifications = relationship("Notification", back_populates="related_document")
    export_jobs = relationship("ExportJob", back_populates="source_document")
    
    def __repr__(self):
        return f"<Document(id={self.id}, document_id='{self.document_id}', status='{self.status}')>"

    @property
    def primary_verdict(self) -> str | None:
        """
        Canonical primary verdict extracted from verification payload.
        Priority: authenticity_details.verdicts -> extraction_summary.verdicts.
        """
        candidates: list[str] = []
        auth_details = self.authenticity_details if isinstance(self.authenticity_details, dict) else {}
        ext_summary = self.extraction_summary if isinstance(self.extraction_summary, dict) else {}
        for src in (auth_details, ext_summary):
            verdicts = src.get("verdicts")
            if isinstance(verdicts, list):
                for v in verdicts:
                    if isinstance(v, str) and v.strip():
                        candidates.append(v.strip())
        return candidates[0] if candidates else None

