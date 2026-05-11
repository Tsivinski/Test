"""Companies API routes."""
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from typing import List

from src.db.database import get_db
from src.models import User, Company
from src.api.dependencies.auth import get_current_user
from src.api.dependencies.rbac import require_admin
from src.api.exceptions import NotFoundError, AuthorizationError
from src.api.pagination import PaginationParams, PaginatedResponse, paginate_query
from .schemas import CompanyCreate, CompanyUpdate, CompanyResponse, CompanyListResponse

router = APIRouter(prefix="/companies", tags=["companies"])


@router.get("/me", response_model=CompanyResponse)
async def get_current_company(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Получение компании текущего пользователя.
    
    Args:
        current_user: Текущий пользователь
        db: Database session
        
    Returns:
        Компания пользователя
    """
    company = db.query(Company).filter(
        Company.id == current_user.company_id
    ).first()
    
    if not company:
        raise NotFoundError("Company", current_user.company_id)
    
    return company


@router.put("/me", response_model=CompanyResponse)
async def update_current_company(
    company_data: CompanyUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Обновление компании текущего пользователя.
    
    Только админы компании или суперадмины могут обновлять компанию.
    
    Args:
        company_data: Данные для обновления
        current_user: Текущий пользователь
        db: Database session
        
    Returns:
        Обновленная компания
    """
    company = db.query(Company).filter(
        Company.id == current_user.company_id
    ).first()
    
    if not company:
        raise NotFoundError("Company", current_user.company_id)
    
    # Проверка прав (только admin может обновлять компанию)
    if current_user.role != "admin":
        raise AuthorizationError("Only admins can update company settings")
    
    # Обновление полей
    update_data = company_data.dict(exclude_unset=True)
    for field, value in update_data.items():
        setattr(company, field, value)
    
    db.commit()
    db.refresh(company)
    
    return company


@router.get("", response_model=PaginatedResponse[CompanyListResponse])
async def list_companies(
    pagination: PaginationParams = Depends(),
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db)
):
    """
    Получение списка всех компаний (только для суперадминов).
    
    Args:
        pagination: Параметры пагинации
        current_user: Текущий пользователь (admin)
        db: Database session
        
    Returns:
        Пагинированный список компаний
    """
    query = db.query(Company).order_by(Company.created_at.desc())
    return paginate_query(query, pagination, db)


@router.post("", response_model=CompanyResponse, status_code=status.HTTP_201_CREATED)
async def create_company(
    company_data: CompanyCreate,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db)
):
    """
    Создание новой компании (только для суперадминов).
    
    Args:
        company_data: Данные компании
        current_user: Текущий пользователь (admin)
        db: Database session
        
    Returns:
        Созданная компания
    """
    company = Company(
        name=company_data.name,
        settings=company_data.settings or {},
        is_active=True,
        created_by=current_user.id
    )
    
    db.add(company)
    db.commit()
    db.refresh(company)
    
    return company


@router.get("/{company_id}", response_model=CompanyResponse)
async def get_company(
    company_id: int,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db)
):
    """
    Получение компании по ID (только для суперадминов).
    
    Args:
        company_id: ID компании
        current_user: Текущий пользователь (admin)
        db: Database session
        
    Returns:
        Информация о компании
    """
    company = db.query(Company).filter(Company.id == company_id).first()
    
    if not company:
        raise NotFoundError("Company", company_id)
    
    return company


@router.put("/{company_id}", response_model=CompanyResponse)
async def update_company(
    company_id: int,
    company_data: CompanyUpdate,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db)
):
    """
    Обновление компании (только для суперадминов).
    
    Args:
        company_id: ID компании
        company_data: Данные для обновления
        current_user: Текущий пользователь (admin)
        db: Database session
        
    Returns:
        Обновленная компания
    """
    company = db.query(Company).filter(Company.id == company_id).first()
    
    if not company:
        raise NotFoundError("Company", company_id)
    
    # Обновление полей
    update_data = company_data.dict(exclude_unset=True)
    for field, value in update_data.items():
        setattr(company, field, value)
    
    db.commit()
    db.refresh(company)
    
    return company


@router.delete("/{company_id}")
async def delete_company(
    company_id: int,
    current_user: User = Depends(require_admin),
    db: Session = Depends(get_db)
):
    """
    Удаление компании (только для суперадминов).
    
    Args:
        company_id: ID компании
        current_user: Текущий пользователь (admin)
        db: Database session
        
    Returns:
        Сообщение об успешном удалении
    """
    company = db.query(Company).filter(Company.id == company_id).first()
    
    if not company:
        raise NotFoundError("Company", company_id)
    
    db.delete(company)
    db.commit()
    
    return {"message": "Company deleted successfully"}

