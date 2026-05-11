"""FileStorage model."""
from sqlalchemy import Column, Integer, String, BigInteger, Boolean, Text, TIMESTAMP
from sqlalchemy.orm import relationship
from sqlalchemy.sql import func
from src.db.json_type import JsonData

from src.db.database import Base

class FileStorage(Base):
    __tablename__ = "file_storage"
    
    id = Column(Integer, primary_key=True, index=True)
    
    # Хеш файла (для дедупликации)
    file_hash = Column(String(64), nullable=False, unique=True, index=True)
    
    # Файл
    file_path = Column(Text, nullable=False, unique=True)
    file_size = Column(BigInteger, nullable=False)
    mime_type = Column(String(100), default="application/pdf")
    
    # Метаданные файла
    model_metadata = Column("metadata", JsonData)
    
    # Статистика использования
    reference_count = Column(Integer, default=0, index=True)
    first_seen_at = Column(TIMESTAMP, nullable=False, server_default=func.now(), index=True)
    last_used_at = Column(TIMESTAMP, index=True)
    
    # Безопасность
    is_quarantined = Column(Boolean, default=False, index=True)
    quarantine_reason = Column(Text)
    
    # Метаданные
    created_at = Column(TIMESTAMP, nullable=False, server_default=func.now())
    updated_at = Column(TIMESTAMP, nullable=False, server_default=func.now(), onupdate=func.now())
    
    def __repr__(self):
        return f"<FileStorage(id={self.id}, file_hash='{self.file_hash}', reference_count={self.reference_count})>"

