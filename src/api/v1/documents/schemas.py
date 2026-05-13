"""Pydantic schemas for documents."""
from pydantic import BaseModel, Field, ConfigDict, field_serializer
from typing import Optional, Dict, Any, Union
from datetime import datetime, date, timezone
from decimal import Decimal


def _serialize_api_temporal(v: Any) -> Any:
    """JSON: datetime в UTC с суффиксом Z; date — только дата (локальный календарный день)."""
    if v is None:
        return None
    if isinstance(v, datetime):
        if v.tzinfo is None:
            dt = v.replace(tzinfo=timezone.utc)
        else:
            dt = v.astimezone(timezone.utc)
        s = dt.isoformat(timespec="seconds")
        return s.replace("+00:00", "Z")
    if isinstance(v, date):
        return v.isoformat()
    return v


class DocumentBase(BaseModel):
    """Базовая схема документа."""
    
    file_name: Optional[str] = Field(None, max_length=255)
    file_size: Optional[int] = None
    file_type: Optional[str] = Field(None, max_length=50)
    check_number: Optional[str] = Field(None, max_length=100)
    check_date: Optional[datetime] = None
    bank_name: Optional[str] = Field(None, max_length=255)
    extracted_amount: Optional[Decimal] = None
    extracted_data: Optional[Dict[str, Any]] = None


class DocumentCreate(DocumentBase):
    """Схема создания документа."""
    pass


class DocumentUpdate(BaseModel):
    """Схема обновления документа."""
    
    file_name: Optional[str] = Field(None, max_length=255)
    check_number: Optional[str] = Field(None, max_length=100)
    check_date: Optional[datetime] = None
    bank_name: Optional[str] = Field(None, max_length=255)
    extracted_amount: Optional[Decimal] = None
    extracted_data: Optional[Dict[str, Any]] = None


class DocumentResponse(DocumentBase):
    """Схема ответа с документом.

    Имена полей API (file_name, bank_name, …) маппятся на колонки ORM (original_filename, extracted_bank, …).
    """

    model_config = ConfigDict(from_attributes=True, populate_by_name=True)

    file_name: Optional[str] = Field(None, max_length=255, validation_alias="original_filename")
    file_type: Optional[str] = Field(None, max_length=50, validation_alias="mime_type")
    check_date: Optional[Union[date, datetime]] = Field(None, validation_alias="extracted_date")
    bank_name: Optional[str] = Field(None, max_length=255, validation_alias="extracted_bank")

    id: int
    document_id: str
    user_id: int
    company_id: int
    status: str
    authenticity_status: Optional[str] = None
    authenticity_score: Optional[float] = None
    primary_verdict: Optional[str] = None
    authenticity_details: Optional[Dict[str, Any]] = None
    processing_time_ms: Optional[int] = None
    processing_started_at: Optional[datetime] = None
    processing_completed_at: Optional[datetime] = None
    file_path: Optional[str] = None
    thumbnail_path: Optional[str] = None
    extraction_summary: Optional[Dict[str, Any]] = None
    ocr_text: Optional[str] = None
    error_message: Optional[str] = None
    metadata_analysis: Optional[Dict[str, Any]] = None
    explainability_data: Optional[Dict[str, Any]] = None
    ai_verdict: Optional[str] = None
    ai_confidence: Optional[float] = None
    created_at: datetime
    updated_at: Optional[datetime] = None

    @field_serializer(
        "created_at",
        "updated_at",
        "processing_started_at",
        "processing_completed_at",
        "check_date",
    )
    def _serialize_temporal_fields(self, v: Any, _info: Any) -> Any:
        return _serialize_api_temporal(v)


class DocumentListResponse(BaseModel):
    """Схема списка документов (те же алиасы к ORM, что и в DocumentResponse)."""

    model_config = ConfigDict(from_attributes=True, populate_by_name=True)

    id: int
    document_id: str
    file_name: Optional[str] = Field(None, validation_alias="original_filename")
    status: str
    authenticity_status: Optional[str] = None
    primary_verdict: Optional[str] = None
    check_number: Optional[str] = None
    check_date: Optional[Union[date, datetime]] = Field(None, validation_alias="extracted_date")
    bank_name: Optional[str] = Field(None, validation_alias="extracted_bank")
    extracted_amount: Optional[Decimal] = None
    created_at: datetime

    @field_serializer("created_at", "check_date")
    def _serialize_list_temporal(self, v: Any, _info: Any) -> Any:
        return _serialize_api_temporal(v)


class DocumentFilter(BaseModel):
    """Параметры фильтрации документов."""
    
    status: Optional[str] = None
    authenticity_status: Optional[str] = None
    primary_verdict: Optional[str] = None
    bank_name: Optional[str] = None
    check_date_from: Optional[datetime] = None
    check_date_to: Optional[datetime] = None
    amount_from: Optional[Decimal] = None
    amount_to: Optional[Decimal] = None

