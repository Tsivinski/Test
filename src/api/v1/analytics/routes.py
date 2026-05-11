"""Analytics and statistics endpoints."""
from pathlib import Path

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
from typing import Optional

from datetime import date, datetime

from src.core.config import settings
from src.db.database import get_db
from src.models import Company, User
from src.api.dependencies.auth import get_current_user
from src.api.dependencies.rbac import require_admin
from src.services.analytics_admin_report_file import OPENPYXL_AVAILABLE, write_admin_analytics_report
from src.services.analytics_compute import (
    compute_analytics_overview,
    compute_analytics_trends,
    compute_bank_statistics,
)

router = APIRouter(prefix="/analytics", tags=["analytics"])


@router.get("/overview")
async def get_analytics_overview(
    date_from: Optional[str] = Query(None, description="Start date (YYYY-MM-DD)"),
    date_to: Optional[str] = Query(None, description="End date (YYYY-MM-DD)"),
    company_id: Optional[int] = Query(None, description="Filter by company (admin only)"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Сводная аналитика по документам."""
    if current_user.role != "admin" and company_id is not None:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="company_id only for admin")
    return compute_analytics_overview(db, current_user, date_from, date_to, company_id)


@router.get("/trends")
async def get_analytics_trends(
    period: str = Query("30d", description="Time period: 7d, 30d, 90d"),
    date_from: Optional[str] = Query(None, description="Начало диапазона YYYY-MM-DD"),
    date_to: Optional[str] = Query(None, description="Конец диапазона YYYY-MM-DD включительно"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Ряд по дням для графиков."""
    return compute_analytics_trends(db, current_user, period, date_from, date_to)


@router.get("/banks")
async def get_bank_statistics(
    limit: int = Query(10, description="Number of top banks to return"),
    date_from: Optional[str] = Query(None, description="YYYY-MM-DD"),
    date_to: Optional[str] = Query(None, description="YYYY-MM-DD включительно"),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    """Статистика по банкам."""
    return compute_bank_statistics(db, current_user, limit, date_from, date_to)


@router.get("/export/report")
async def export_analytics_report_admin(
    date_from: str = Query(..., description="Начало периода YYYY-MM-DD"),
    date_to: str = Query(..., description="Конец периода YYYY-MM-DD включительно"),
    company_id: Optional[int] = Query(None, description="Ограничить сводку по компании (только admin)"),
    report_format: str = Query("pdf", description="pdf, xlsx или json"),
    db: Session = Depends(get_db),
    admin_user: User = Depends(require_admin),
):
    """
    Экспорт сводного отчёта аналитики (все компании или фильтр company_id).
    Доступно только роли admin.
    """
    if date_from > date_to:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="date_from must be <= date_to")

    fmt = (report_format or "pdf").lower()
    if fmt not in ("pdf", "xlsx", "json"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="report_format must be pdf, xlsx or json",
        )

    if fmt == "xlsx" and not OPENPYXL_AVAILABLE:
        fmt = "json"

    overview = compute_analytics_overview(db, admin_user, date_from, date_to, company_id)
    trends = compute_analytics_trends(db, admin_user, "30d", date_from, date_to)
    banks = compute_bank_statistics(db, admin_user, 500, date_from, date_to)

    d0 = date.fromisoformat(date_from)
    d1 = date.fromisoformat(date_to)
    period_days = (d1 - d0).days + 1
    date_range_label = f"{date_from} — {date_to} ({period_days} дн.)"

    company_name: str | None = None
    if company_id is not None:
        co = db.get(Company, company_id)
        company_name = co.name if co else None

    meta = {
        "generated_at_utc": datetime.utcnow().isoformat() + "Z",
        "admin_email": admin_user.email or "",
        "date_from": date_from,
        "date_to": date_to,
        "date_range_label": date_range_label,
        "period_days": period_days,
        "company_id": company_id if company_id is not None else "all",
        "company_name": company_name,
        "period_label": trends.get("period", "custom"),
        "format": fmt,
    }

    out_dir = Path(settings.UPLOAD_DIR).parent / "exports" / "analytics_reports"
    try:
        path, media_type = write_admin_analytics_report(
            out_dir,
            meta,
            overview,
            trends,
            banks,
            report_format=fmt,
        )
    except FileNotFoundError as e:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail=str(e),
        ) from e

    return FileResponse(
        path=str(path),
        filename=path.name,
        media_type=media_type,
    )
