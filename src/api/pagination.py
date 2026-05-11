"""Pagination utilities."""
from typing import Generic, TypeVar, List, Optional
from pydantic import BaseModel, Field
from sqlalchemy.orm import Query
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession


T = TypeVar('T')


class PaginationParams(BaseModel):
    """Параметры пагинации."""
    
    page: int = Field(1, ge=1, description="Номер страницы")
    # Дашборд и списки могут запрашивать до 1000 записей за раз (см. frontend getDocuments limit).
    page_size: int = Field(20, ge=1, le=1000, description="Размер страницы")
    
    @property
    def offset(self) -> int:
        """Вычисление offset для SQL запроса."""
        return (self.page - 1) * self.page_size
    
    @property
    def limit(self) -> int:
        """Limit для SQL запроса."""
        return self.page_size


class PaginatedResponse(BaseModel, Generic[T]):
    """Ответ с пагинацией."""
    
    items: List[T]
    total: int
    page: int
    page_size: int
    total_pages: int
    has_next: bool
    has_prev: bool
    
    class Config:
        from_attributes = True


def paginate_query(
    query: Query,
    pagination: PaginationParams,
    db
) -> PaginatedResponse:
    """
    Пагинация SQLAlchemy Query (синхронная версия).
    
    Args:
        query: SQLAlchemy Query
        pagination: Параметры пагинации
        db: Database session
        
    Returns:
        PaginatedResponse с результатами
    """
    # Получение общего количества
    total = query.count()
    
    # Получение элементов
    items = query.offset(pagination.offset).limit(pagination.limit).all()
    
    # Вычисление метаданных
    total_pages = (total + pagination.page_size - 1) // pagination.page_size
    has_next = pagination.page < total_pages
    has_prev = pagination.page > 1
    
    return PaginatedResponse(
        items=items,
        total=total,
        page=pagination.page,
        page_size=pagination.page_size,
        total_pages=total_pages,
        has_next=has_next,
        has_prev=has_prev
    )


async def paginate_query_async(
    query,
    pagination: PaginationParams,
    db: AsyncSession
) -> PaginatedResponse:
    """
    Пагинация SQLAlchemy Query (асинхронная версия).
    
    Args:
        query: SQLAlchemy Select
        pagination: Параметры пагинации
        db: Async database session
        
    Returns:
        PaginatedResponse с результатами
    """
    # Получение общего количества
    count_query = select(func.count()).select_from(query.subquery())
    result = await db.execute(count_query)
    total = result.scalar()
    
    # Получение элементов
    paginated_query = query.offset(pagination.offset).limit(pagination.limit)
    result = await db.execute(paginated_query)
    items = result.scalars().all()
    
    # Вычисление метаданных
    total_pages = (total + pagination.page_size - 1) // pagination.page_size
    has_next = pagination.page < total_pages
    has_prev = pagination.page > 1
    
    return PaginatedResponse(
        items=items,
        total=total,
        page=pagination.page,
        page_size=pagination.page_size,
        total_pages=total_pages,
        has_next=has_next,
        has_prev=has_prev
    )

