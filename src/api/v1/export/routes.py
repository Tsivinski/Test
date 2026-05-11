"""Export API routes."""
from fastapi import APIRouter, Depends, HTTPException, status, Query
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
from typing import Optional
from datetime import datetime

from src.db.database import get_db
from src.models import User, Document
from src.api.dependencies.auth import get_current_user
from src.integrations.export_service import ExportService

router = APIRouter(prefix="/export", tags=["export"])

export_service = ExportService()


@router.get("/documents/csv")
async def export_documents_csv(
    status_filter: Optional[str] = Query(None, description="Фильтр по статусу"),
    date_from: Optional[datetime] = Query(None, description="Дата начала"),
    date_to: Optional[datetime] = Query(None, description="Дата конца"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Экспорт документов в CSV.
    
    Args:
        status_filter: Фильтр по статусу
        date_from: Дата начала
        date_to: Дата конца
        current_user: Текущий пользователь
        db: Database session
        
    Returns:
        CSV файл
    """
    # Базовый запрос
    query = db.query(Document).filter(Document.user_id == current_user.id)
    
    # Применение фильтров
    if status_filter:
        query = query.filter(Document.status == status_filter)
    
    if date_from:
        query = query.filter(Document.created_at >= date_from)
    
    if date_to:
        query = query.filter(Document.created_at <= date_to)
    
    documents = query.all()
    
    if not documents:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No documents found"
        )
    
    # Экспорт
    filepath = export_service.export_to_csv(documents)
    
    return FileResponse(
        path=str(filepath),
        filename=filepath.name,
        media_type='text/csv'
    )


@router.get("/documents/excel")
async def export_documents_excel(
    status_filter: Optional[str] = Query(None, description="Фильтр по статусу"),
    date_from: Optional[datetime] = Query(None, description="Дата начала"),
    date_to: Optional[datetime] = Query(None, description="Дата конца"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Экспорт документов в Excel.
    
    Args:
        status_filter: Фильтр по статусу
        date_from: Дата начала
        date_to: Дата конца
        current_user: Текущий пользователь
        db: Database session
        
    Returns:
        Excel файл
    """
    # Базовый запрос
    query = db.query(Document).filter(Document.user_id == current_user.id)
    
    # Применение фильтров
    if status_filter:
        query = query.filter(Document.status == status_filter)
    
    if date_from:
        query = query.filter(Document.created_at >= date_from)
    
    if date_to:
        query = query.filter(Document.created_at <= date_to)
    
    documents = query.all()
    
    if not documents:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No documents found"
        )
    
    # Экспорт
    try:
        filepath = export_service.export_to_excel(documents)
    except ImportError as e:
        raise HTTPException(
            status_code=status.HTTP_501_NOT_IMPLEMENTED,
            detail=str(e)
        )
    
    return FileResponse(
        path=str(filepath),
        filename=filepath.name,
        media_type='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    )


@router.get("/documents/json")
async def export_documents_json(
    status_filter: Optional[str] = Query(None, description="Фильтр по статусу"),
    date_from: Optional[datetime] = Query(None, description="Дата начала"),
    date_to: Optional[datetime] = Query(None, description="Дата конца"),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Экспорт документов в JSON.
    
    Args:
        status_filter: Фильтр по статусу
        date_from: Дата начала
        date_to: Дата конца
        current_user: Текущий пользователь
        db: Database session
        
    Returns:
        JSON файл
    """
    # Базовый запрос
    query = db.query(Document).filter(Document.user_id == current_user.id)
    
    # Применение фильтров
    if status_filter:
        query = query.filter(Document.status == status_filter)
    
    if date_from:
        query = query.filter(Document.created_at >= date_from)
    
    if date_to:
        query = query.filter(Document.created_at <= date_to)
    
    documents = query.all()
    
    if not documents:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="No documents found"
        )
    
    # Экспорт
    filepath = export_service.export_to_json(documents)
    
    return FileResponse(
        path=str(filepath),
        filename=filepath.name,
        media_type='application/json'
    )

