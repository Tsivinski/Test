"""ML inference endpoints."""
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, status, BackgroundTasks
from sqlalchemy.orm import Session
from pathlib import Path
from typing import List
import logging

from src.db.database import get_db
from src.models import User, Document
from src.models.enums import ProcessingStatus
from src.api.dependencies.auth import get_current_user
from src.api.exceptions import NotFoundError
from src.services.file_storage import FileStorageService
from src.verification.pipeline import run_verification_for_document

router = APIRouter(prefix="/ml", tags=["ml"])
logger = logging.getLogger(__name__)

file_storage = FileStorageService()


def process_document_task(document_id: str):
    """Фоновая проверка чека (единый пайплайн)."""
    try:
        logger.info(
            "process_document_task start document_id=%s",
            document_id,
        )
        run_verification_for_document(document_id)
    except Exception as e:
        logger.exception("Error in process_document_task: %s", e)


@router.post("/process/{document_id}")
async def process_document(
    document_id: str,
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Запуск обработки документа.
    
    Args:
        document_id: ID документа
        background_tasks: Background tasks
        current_user: Текущий пользователь
        db: Database session
        
    Returns:
        Сообщение о запуске обработки
    """
    # Получение документа
    document = db.query(Document).filter(
        Document.document_id == document_id
    ).first()
    
    if not document:
        raise NotFoundError("Document", document_id)
    
    # Проверка прав доступа
    if document.user_id != current_user.id and current_user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You don't have access to this document"
        )
    
    # Получение пути к файлу
    file_path = file_storage.storage_root / document.file_path
    
    if not file_path.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="File not found on disk"
        )

    now = datetime.utcnow()
    document.status = ProcessingStatus.PROCESSING.value
    document.processing_started_at = now
    document.processing_completed_at = None
    document.processing_time_ms = None
    document.error_message = None
    db.commit()
    db.refresh(document)
    logger.info(
        "process queued document_id=%s status=%s processing_started_at=%s",
        document_id,
        document.status,
        document.processing_started_at.isoformat() if document.processing_started_at else None,
    )

    background_tasks.add_task(process_document_task, document_id)
    
    return {
        "message": "Document processing started",
        "document_id": document_id,
        "status": "processing"
    }


@router.post("/batch-process")
async def batch_process_documents(
    document_ids: List[str],
    background_tasks: BackgroundTasks,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Пакетная обработка документов.
    
    Args:
        document_ids: Список ID документов
        background_tasks: Background tasks
        current_user: Текущий пользователь
        db: Database session
        
    Returns:
        Статус запуска пакетной обработки
    """
    processed_ids = []
    failed_ids = []
    
    for doc_id in document_ids:
        try:
            # Получение документа
            document = db.query(Document).filter(
                Document.document_id == doc_id
            ).first()
            
            if not document:
                failed_ids.append({"id": doc_id, "reason": "Not found"})
                continue
            
            # Проверка прав доступа
            if document.user_id != current_user.id and current_user.role != "admin":
                failed_ids.append({"id": doc_id, "reason": "Access denied"})
                continue
            
            # Получение пути к файлу
            file_path = file_storage.storage_root / document.file_path
            
            if not file_path.exists():
                failed_ids.append({"id": doc_id, "reason": "File not found"})
                continue

            now = datetime.utcnow()
            document.status = ProcessingStatus.PROCESSING.value
            document.processing_started_at = now
            document.processing_completed_at = None
            document.processing_time_ms = None
            document.error_message = None
            db.commit()
            db.refresh(document)
            logger.info(
                "batch process queued document_id=%s processing_started_at=%s",
                doc_id,
                document.processing_started_at.isoformat() if document.processing_started_at else None,
            )

            background_tasks.add_task(process_document_task, doc_id)
            
            processed_ids.append(doc_id)
            
        except Exception as e:
            logger.error(f"Error queuing document {doc_id}: {e}")
            failed_ids.append({"id": doc_id, "reason": str(e)})
    
    return {
        "message": "Batch processing started",
        "processed_count": len(processed_ids),
        "failed_count": len(failed_ids),
        "processed_ids": processed_ids,
        "failed_ids": failed_ids
    }


@router.get("/processing-status/{document_id}")
async def get_processing_status(
    document_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Получение статуса обработки документа.
    
    Args:
        document_id: ID документа
        current_user: Текущий пользователь
        db: Database session
        
    Returns:
        Статус обработки
    """
    # Получение документа
    document = db.query(Document).filter(
        Document.document_id == document_id
    ).first()
    
    if not document:
        raise NotFoundError("Document", document_id)
    
    # Проверка прав доступа
    if document.user_id != current_user.id and current_user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You don't have access to this document"
        )
    
    summary = document.extraction_summary if isinstance(document.extraction_summary, dict) else {}
    return {
        "document_id": document_id,
        "status": document.status,
        "authenticity_status": document.authenticity_status,
        "authenticity_score": float(document.authenticity_score) if document.authenticity_score is not None else None,
        "bank_name": document.extracted_bank,
        "extracted_amount": float(document.extracted_amount) if document.extracted_amount else None,
        "check_date": document.extracted_date.isoformat() if document.extracted_date else None,
        "check_number": document.extracted_transaction_id,
        "verdicts": summary.get("verdicts", []),
        "verification": summary,
        "error_message": document.error_message,
    }

