"""Document upload endpoints."""
from fastapi import APIRouter, Depends, UploadFile, File, HTTPException, status, BackgroundTasks
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
from pathlib import Path
import secrets
import logging

from src.db.database import get_db
from src.models import User, Document
from src.models.enums import ProcessingStatus
from src.api.dependencies.auth import get_current_user
from src.api.exceptions import ValidationError
from src.services.file_storage import FileStorageService
from src.services.file_validator import FileValidator
from src.services.image_processor import ImageProcessor
router = APIRouter()
logger = logging.getLogger(__name__)

file_storage = FileStorageService()
file_validator = FileValidator()
image_processor = ImageProcessor()


def process_document_background(document_id: str):
    """Фоновая проверка чека (единый пайплайн); своя DB-сессия."""
    from src.verification.pipeline import run_verification_for_document

    try:
        run_verification_for_document(document_id)
        logger.info("Document verification finished: %s", document_id)
    except Exception as e:
        logger.exception("Error processing document %s: %s", document_id, e)


@router.post("/upload", status_code=status.HTTP_201_CREATED)
async def upload_document(
    file: UploadFile = File(...),
    background_tasks: BackgroundTasks = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Загрузка документа.
    
    Args:
        file: Загружаемый файл
        background_tasks: Background tasks для асинхронной обработки
        current_user: Текущий пользователь
        db: Database session
        
    Returns:
        Информация о загруженном документе
    """
    # Валидация имени файла
    if not file.filename:
        raise ValidationError("Filename is required")
    
    # Санитизация имени файла
    safe_filename = file_validator.sanitize_filename(file.filename)
    
    # Проверка расширения
    if not file_validator.validate_file_extension(safe_filename):
        raise ValidationError(
            f"Invalid file extension. Allowed: {', '.join(file_validator.ALLOWED_EXTENSIONS)}"
        )
    
    # Генерация document_id
    document_id = f"doc_{secrets.token_urlsafe(16)}"
    
    # Сохранение файла во временную директорию для валидации
    temp_path = file_storage.temp_dir / f"{document_id}_{safe_filename}"
    
    try:
        # Сохранение файла
        with open(temp_path, 'wb') as f:
            content = await file.read()
            f.write(content)
        
        file_size = temp_path.stat().st_size
        
        # Валидация размера и MIME типа
        is_valid, error_message = file_validator.validate_file(
            safe_filename,
            file_size,
            temp_path
        )
        
        if not is_valid:
            temp_path.unlink()
            raise ValidationError(error_message)
        
        # Перемещение файла в постоянное хранилище
        final_path = file_storage.get_document_file_path(
            current_user.company_id,
            current_user.id,
            document_id,
            safe_filename
        )
        
        temp_path.rename(final_path)
        
        # Вычисление хеша файла
        file_hash = file_storage.calculate_file_hash(final_path)

        ext = Path(safe_filename).suffix.lower()
        mime_map = {
            ".pdf": "application/pdf",
            ".png": "image/png",
            ".jpg": "image/jpeg",
            ".jpeg": "image/jpeg",
        }
        mime_type = mime_map.get(ext, "application/octet-stream")

        # Создание записи в БД
        document = Document(
            document_id=document_id,
            user_id=current_user.id,
            company_id=current_user.company_id,
            filename=safe_filename,
            original_filename=file.filename or safe_filename,
            file_size=file_size,
            file_path=str(final_path.relative_to(file_storage.storage_root)),
            file_hash=file_hash,
            mime_type=mime_type,
            status=ProcessingStatus.PENDING.value,
        )
        
        db.add(document)
        db.commit()
        db.refresh(document)
        
        # Добавление фоновой обработки (полный конвейер проверки)
        if background_tasks:
            background_tasks.add_task(process_document_background, document_id)
        
        return {
            "document_id": document_id,
            "filename": safe_filename,
            "file_size": file_size,
            "file_hash": file_hash,
            "status": document.status,
            "message": "File uploaded successfully"
        }
        
    except ValidationError:
        # Удаление временного файла
        if temp_path.exists():
            temp_path.unlink()
        raise
        
    except Exception as e:
        # Удаление временного файла
        if temp_path.exists():
            temp_path.unlink()
        
        logger.error(f"Error uploading file: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Error uploading file: {str(e)}"
        )


@router.get("/{document_id}/download")
async def download_document(
    document_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Скачивание документа.
    
    Args:
        document_id: ID документа
        current_user: Текущий пользователь
        db: Database session
        
    Returns:
        Файл документа
    """
    # Получение документа
    document = db.query(Document).filter(
        Document.document_id == document_id
    ).first()
    
    if not document:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found"
        )
    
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
    
    return FileResponse(
        path=str(file_path),
        filename=document.original_filename or document.filename,
        media_type='application/octet-stream'
    )


@router.get("/{document_id}/thumbnail")
async def get_document_thumbnail(
    document_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Получение thumbnail документа.
    
    Args:
        document_id: ID документа
        current_user: Текущий пользователь
        db: Database session
        
    Returns:
        Thumbnail изображение
    """
    # Получение документа
    document = db.query(Document).filter(
        Document.document_id == document_id
    ).first()
    
    if not document:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found"
        )
    
    # Проверка прав доступа
    if document.user_id != current_user.id and current_user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You don't have access to this document"
        )
    
    # Проверка наличия thumbnail
    if not document.thumbnail_path:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Thumbnail not available"
        )
    
    # Получение пути к thumbnail
    thumbnail_path = file_storage.storage_root / document.thumbnail_path
    
    if not thumbnail_path.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Thumbnail file not found"
        )
    
    return FileResponse(
        path=str(thumbnail_path),
        media_type='image/jpeg'
    )


@router.get("/{document_id}/preview")
async def get_document_preview(
    document_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Получение high-res preview документа для страницы просмотра.
    """
    document = db.query(Document).filter(
        Document.document_id == document_id
    ).first()

    if not document:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Document not found"
        )

    if document.user_id != current_user.id and current_user.role != "admin":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="You don't have access to this document"
        )

    source_path = file_storage.storage_root / document.file_path
    if not source_path.exists():
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="File not found on disk"
        )

    preview_path = file_storage.get_thumbnail_path(document.document_id, "preview.jpg")
    if not preview_path.exists():
        created = image_processor.create_document_preview(
            source_path=source_path,
            output_path=preview_path,
            max_side=2200,
            quality=93,
        )
        if not created or not created.exists():
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Preview generation failed"
            )

    return FileResponse(
        path=str(preview_path),
        media_type='image/jpeg'
    )

