"""Общая логика расчёта аналитики (overview, trends, banks) для API и экспорта."""
from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any, Optional

from sqlalchemy.orm import Session

from src.models import Document, User
from src.models.enums import ProcessingStatus


def parse_range_end_exclusive(date_to: str) -> datetime:
    return datetime.fromisoformat(date_to) + timedelta(days=1)


def compute_analytics_overview(
    db: Session,
    user: User,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
    company_id: Optional[int] = None,
) -> dict[str, Any]:
    query = db.query(Document)

    if user.role != "admin":
        query = query.filter(Document.company_id == user.company_id)
    elif company_id is not None:
        query = query.filter(Document.company_id == company_id)

    if date_from:
        query = query.filter(Document.created_at >= datetime.fromisoformat(date_from))
    if date_to:
        query = query.filter(Document.created_at < parse_range_end_exclusive(date_to))

    documents = query.all()
    total_count = len(documents)

    if total_count == 0:
        return {
            "total_documents": 0,
            "documents_today": 0,
            "success_rate": 0,
            "average_processing_time": 0,
            "status_distribution": {},
            "authenticity_distribution": {},
            "verdict_distribution": {},
            "top_banks": [],
        }

    completed_count = sum(1 for d in documents if d.status == "completed")
    success_rate = (completed_count / total_count * 100) if total_count > 0 else 0

    today_start = datetime.utcnow().replace(hour=0, minute=0, second=0, microsecond=0)
    documents_today = sum(1 for d in documents if d.created_at and d.created_at >= today_start)

    status_dist: dict[str, int] = {}
    for doc in documents:
        status_dist[doc.status] = status_dist.get(doc.status, 0) + 1

    auth_dist: dict[str, int] = {}
    for doc in documents:
        if doc.authenticity_status:
            auth_dist[doc.authenticity_status] = auth_dist.get(doc.authenticity_status, 0) + 1

    verdict_dist: dict[str, int] = {}
    for doc in documents:
        primary_verdict = None
        details = doc.authenticity_details if isinstance(doc.authenticity_details, dict) else {}
        summary = doc.extraction_summary if isinstance(doc.extraction_summary, dict) else {}
        for src in (details, summary):
            verdicts = src.get("verdicts")
            if isinstance(verdicts, list):
                primary_verdict = next(
                    (v.strip() for v in verdicts if isinstance(v, str) and v.strip()),
                    None,
                )
                if primary_verdict:
                    break
        if primary_verdict:
            verdict_dist[primary_verdict] = verdict_dist.get(primary_verdict, 0) + 1

    bank_counts: dict[str, int] = {}
    for doc in documents:
        bank = getattr(doc, "extracted_bank", None)
        if bank:
            bank_counts[bank] = bank_counts.get(bank, 0) + 1

    top_banks = [
        {"bank_name": bank, "count": count}
        for bank, count in sorted(bank_counts.items(), key=lambda x: x[1], reverse=True)[:10]
    ]

    completed_ms = [
        int(d.processing_time_ms)
        for d in documents
        if d.status == ProcessingStatus.COMPLETED.value
        and d.processing_time_ms is not None
        and d.processing_time_ms > 0
    ]
    average_processing_time = (
        round(sum(completed_ms) / len(completed_ms) / 1000, 1) if completed_ms else 0
    )

    return {
        "total_documents": total_count,
        "documents_today": documents_today,
        "success_rate": round(success_rate, 2),
        "average_processing_time": average_processing_time,
        "status_distribution": status_dist,
        "authenticity_distribution": auth_dist,
        "verdict_distribution": verdict_dist,
        "top_banks": top_banks,
    }


def compute_analytics_trends(
    db: Session,
    user: User,
    period: str = "30d",
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
) -> dict[str, Any]:
    days_map = {"7d": 7, "30d": 30, "90d": 90}
    today = datetime.utcnow().date()

    if date_from and date_to:
        range_start = datetime.fromisoformat(date_from)
        range_end_excl = parse_range_end_exclusive(date_to)
        if range_start >= range_end_excl:
            return {"period": "custom", "time_series": [], "date_from": date_from, "date_to": date_to}
        series_start = range_start.date()
        series_end = min((range_end_excl - timedelta(days=1)).date(), today)
        query = db.query(Document).filter(
            Document.created_at >= range_start,
            Document.created_at < range_end_excl,
        )
        period_label = "custom"
    else:
        days = days_map.get(period, 30)
        range_start = datetime.utcnow() - timedelta(days=days)
        series_start = range_start.date()
        series_end = today
        query = db.query(Document).filter(Document.created_at >= range_start)
        period_label = period

    if user.role != "admin":
        query = query.filter(Document.company_id == user.company_id)

    documents = query.all()

    daily_counts: dict[str, int] = {}
    for doc in documents:
        if doc.created_at:
            date_key = doc.created_at.date().isoformat()
            daily_counts[date_key] = daily_counts.get(date_key, 0) + 1

    time_series = []
    current_date = series_start
    while current_date <= series_end:
        date_key = current_date.isoformat()
        time_series.append({"date": date_key, "count": daily_counts.get(date_key, 0)})
        current_date += timedelta(days=1)

    out: dict[str, Any] = {
        "period": period_label,
        "time_series": time_series,
    }
    if date_from and date_to:
        out["date_from"] = date_from
        out["date_to"] = date_to
    return out


def compute_bank_statistics(
    db: Session,
    user: User,
    limit: int = 10,
    date_from: Optional[str] = None,
    date_to: Optional[str] = None,
) -> dict[str, Any]:
    query = db.query(Document).filter(Document.extracted_bank.isnot(None))

    if user.role != "admin":
        query = query.filter(Document.company_id == user.company_id)

    if date_from:
        query = query.filter(Document.created_at >= datetime.fromisoformat(date_from))
    if date_to:
        query = query.filter(Document.created_at < parse_range_end_exclusive(date_to))

    documents = query.all()

    bank_stats: dict[str, dict] = {}
    for doc in documents:
        bank = doc.extracted_bank
        if bank not in bank_stats:
            bank_stats[bank] = {
                "bank_name": bank,
                "total_count": 0,
                "authentic_count": 0,
                "average_confidence": [],
            }

        bank_stats[bank]["total_count"] += 1
        if doc.authenticity_status == "authentic":
            bank_stats[bank]["authentic_count"] += 1
        conf = doc.authenticity_confidence or doc.authenticity_score
        if conf is not None:
            bank_stats[bank]["average_confidence"].append(float(conf))

    results = []
    for bank, stats in bank_stats.items():
        avg_conf = (
            sum(stats["average_confidence"]) / len(stats["average_confidence"])
            if stats["average_confidence"]
            else 0
        )
        accuracy = (
            stats["authentic_count"] / stats["total_count"] * 100
            if stats["total_count"] > 0
            else 0
        )

        results.append({
            "bank_name": bank,
            "document_count": stats["total_count"],
            "authenticity_rate": round(accuracy, 2),
            "average_confidence": round(avg_conf, 2),
        })

    results.sort(key=lambda x: x["document_count"], reverse=True)

    return {
        "banks": results[:limit],
        "total_banks": len(results),
    }
