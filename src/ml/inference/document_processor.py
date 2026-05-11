"""Обработка документа через единый конвейер проверки чека."""
from pathlib import Path
from typing import Optional
from sqlalchemy.orm import Session
import logging

from src.models import Document
from src.services.file_storage import FileStorageService
from src.verification.pipeline import CheckVerificationPipeline

logger = logging.getLogger(__name__)


class DocumentProcessor:
    """Делегирует проверку в CheckVerificationPipeline (парсинг + визуал + метаданные + дубликаты)."""

    def __init__(self, db: Session):
        self.db = db
        self._storage = FileStorageService()

    def process_document(
        self,
        document_id: str,
        file_path: Path,
    ) -> Optional[Document]:
        document = self.db.query(Document).filter(
            Document.document_id == document_id
        ).first()

        if not document:
            logger.error(f"Document not found: {document_id}")
            return None

        path = file_path
        if not path.is_absolute():
            path = self._storage.storage_root / document.file_path

        try:
            CheckVerificationPipeline(self.db, self._storage.storage_root).run(document, path)
            self.db.refresh(document)
            return document
        except Exception:
            logger.exception("Document processing failed: %s", document_id)
            return None
