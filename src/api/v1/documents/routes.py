"""Documents API routes."""
from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from typing import List, Optional

from src.db.database import get_db
from src.models import User, Document
from src.models.enums import UserRole
from src.api.dependencies.auth import get_current_user
from src.api.exceptions import NotFoundError, AuthorizationError
from src.api.pagination import PaginationParams, PaginatedResponse, paginate_query
from .schemas import (
    DocumentCreate, DocumentUpdate, DocumentResponse, 
    DocumentListResponse, DocumentFilter
)

router = APIRouter(prefix="/documents", tags=["documents"])


def _extract_primary_verdict(document: Document) -> str | None:
    details = document.authenticity_details if isinstance(document.authenticity_details, dict) else {}
    summary = document.extraction_summary if isinstance(document.extraction_summary, dict) else {}
    for src in (details, summary):
        verdicts = src.get("verdicts")
        if isinstance(verdicts, list):
            for verdict in verdicts:
                if isinstance(verdict, str) and verdict.strip():
                    return verdict.strip()
    return None


def _paginate_items(items: list[Document], pagination: PaginationParams) -> PaginatedResponse:
    total = len(items)
    start = pagination.offset
    end = start + pagination.limit
    page_items = items[start:end]
    total_pages = (total + pagination.page_size - 1) // pagination.page_size if total > 0 else 0
    return PaginatedResponse(
        items=page_items,
        total=total,
        page=pagination.page,
        page_size=pagination.page_size,
        total_pages=total_pages,
        has_next=pagination.page < total_pages,
        has_prev=pagination.page > 1,
    )


@router.get("", response_model=PaginatedResponse[DocumentListResponse])
async def list_documents(
    pagination: PaginationParams = Depends(),
    filter_params: DocumentFilter = Depends(),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Получение списка документов текущего пользователя.
    
    Args:
        pagination: Параметры пагинации
        filter_params: Параметры фильтрации
        current_user: Текущий пользователь
        db: Database session
        
    Returns:
        Пагинированный список документов
    """
    # Базовый запрос: пользователь видит только свои документы; админ — все
    query = db.query(Document)
    if current_user.role != UserRole.ADMIN.value:
        query = query.filter(Document.user_id == current_user.id)
    
    # Применение фильтров
    if filter_params.status:
        query = query.filter(Document.status == filter_params.status)
    
    if filter_params.authenticity_status:
        query = query.filter(
            Document.authenticity_status == filter_params.authenticity_status
        )
    
    if filter_params.bank_name:
        query = query.filter(
            Document.extracted_bank.ilike(f"%{filter_params.bank_name}%")
        )
    
    if filter_params.check_date_from:
        query = query.filter(
            Document.extracted_date >= filter_params.check_date_from.date()
        )
    
    if filter_params.check_date_to:
        query = query.filter(
            Document.extracted_date <= filter_params.check_date_to.date()
        )
    
    if filter_params.amount_from:
        query = query.filter(Document.extracted_amount >= filter_params.amount_from)
    
    if filter_params.amount_to:
        query = query.filter(Document.extracted_amount <= filter_params.amount_to)
    
    # Сортировка по дате создания (новые первыми)
    query = query.order_by(Document.created_at.desc())

    # primary_verdict вычисляется из JSON payload, поэтому фильтрация идёт post-query.
    if filter_params.primary_verdict:
        want = filter_params.primary_verdict.strip().lower()
        items = [d for d in query.all() if (_extract_primary_verdict(d) or "").lower() == want]
        return _paginate_items(items, pagination)

    # Пагинация
    return paginate_query(query, pagination, db)


@router.get("/{document_id}", response_model=DocumentResponse)
async def get_document(
    document_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Получение документа по ID.
    
    Args:
        document_id: ID документа
        current_user: Текущий пользователь
        db: Database session
        
    Returns:
        Информация о документе
    """
    document = db.query(Document).filter(
        Document.document_id == document_id
    ).first()
    
    if not document:
        raise NotFoundError("Document", document_id)
    
    # Проверка прав доступа
    if document.user_id != current_user.id and current_user.role != "admin":
        raise AuthorizationError("You don't have access to this document")
    
    return document


@router.put("/{document_id}", response_model=DocumentResponse)
async def update_document(
    document_id: str,
    document_data: DocumentUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Обновление документа.
    
    Args:
        document_id: ID документа
        document_data: Данные для обновления
        current_user: Текущий пользователь
        db: Database session
        
    Returns:
        Обновленный документ
    """
    document = db.query(Document).filter(
        Document.document_id == document_id
    ).first()
    
    if not document:
        raise NotFoundError("Document", document_id)
    
    # Проверка прав доступа
    if document.user_id != current_user.id and current_user.role != "admin":
        raise AuthorizationError("You don't have access to this document")
    
    # Обновление полей (имена в JSON ≠ имена колонок ORM)
    update_data = document_data.model_dump(exclude_unset=True)
    api_to_orm = {
        "file_name": "original_filename",
        "bank_name": "extracted_bank",
        "check_date": "extracted_date",
    }
    for field, value in update_data.items():
        orm_attr = api_to_orm.get(field, field)
        if hasattr(document, orm_attr):
            setattr(document, orm_attr, value)
    
    db.commit()
    db.refresh(document)
    
    return document


@router.delete("/{document_id}")
async def delete_document(
    document_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Удаление документа.
    
    Args:
        document_id: ID документа
        current_user: Текущий пользователь
        db: Database session
        
    Returns:
        Сообщение об успешном удалении
    """
    document = db.query(Document).filter(
        Document.document_id == document_id
    ).first()
    
    if not document:
        raise NotFoundError("Document", document_id)
    
    # Проверка прав доступа
    if document.user_id != current_user.id and current_user.role != "admin":
        raise AuthorizationError("You don't have access to this document")
    
    db.delete(document)
    db.commit()
    
    return {"message": "Document deleted successfully"}

