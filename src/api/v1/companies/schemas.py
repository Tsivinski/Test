"""Pydantic schemas for companies."""
from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime


class CompanyBase(BaseModel):
    """Базовая схема компании."""
    
    name: str = Field(..., min_length=1, max_length=255)
    settings: Optional[dict] = None


class CompanyCreate(CompanyBase):
    """Схема создания компании."""
    pass


class CompanyUpdate(BaseModel):
    """Схема обновления компании."""
    
    name: Optional[str] = Field(None, min_length=1, max_length=255)
    settings: Optional[dict] = None


class CompanyResponse(BaseModel):
    """Схема ответа с компанией."""
    
    id: int
    name: str
    settings: Optional[dict]
    is_active: bool
    created_by: Optional[int]
    created_at: datetime
    updated_at: Optional[datetime]
    
    class Config:
        from_attributes = True


class CompanyListResponse(BaseModel):
    """Схема списка компаний."""
    
    id: int
    name: str
    is_active: bool
    created_at: datetime
    
    class Config:
        from_attributes = True

