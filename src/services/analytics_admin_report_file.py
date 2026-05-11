"""Файл отчёта аналитики для администраторов (PDF, Excel или JSON)."""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path
from typing import Any

try:
    import openpyxl
    from openpyxl.styles import Font

    OPENPYXL_AVAILABLE = True
except ImportError:
    OPENPYXL_AVAILABLE = False


def write_admin_analytics_report(
    output_dir: Path,
    meta: dict[str, Any],
    overview: dict[str, Any],
    trends: dict[str, Any],
    banks: dict[str, Any],
    report_format: str = "pdf",
) -> tuple[Path, str]:
    """
    Пишет отчёт в output_dir.

    Args:
        report_format: pdf (оформленный документ), xlsx, json.

    Returns:
        (path, media_type)
    """
    fmt = (report_format or "pdf").lower()
    if fmt == "pdf":
        from src.services.analytics_admin_report_pdf import write_admin_analytics_report_pdf

        return write_admin_analytics_report_pdf(output_dir, meta, overview, trends, banks)

    output_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")

    if fmt == "xlsx" and OPENPYXL_AVAILABLE:
        path = output_dir / f"analytics_report_{stamp}.xlsx"
        _write_xlsx(path, meta, overview, trends, banks)
        return path, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"

    path = output_dir / f"analytics_report_{stamp}.json"
    payload = {"meta": meta, "overview": overview, "trends": trends, "banks": banks}
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return path, "application/json"


def _write_xlsx(
    path: Path,
    meta: dict[str, Any],
    overview: dict[str, Any],
    trends: dict[str, Any],
    banks: dict[str, Any],
) -> None:
    wb = openpyxl.Workbook()
    bold = Font(bold=True)

    ws0 = wb.active
    ws0.title = "Параметры"
    ws0["A1"] = "Параметр"
    ws0["B1"] = "Значение"
    ws0["A1"].font = bold
    ws0["B1"].font = bold
    row = 2
    for k, v in meta.items():
        ws0.cell(row=row, column=1, value=k)
        ws0.cell(row=row, column=2, value=str(v))
        row += 1

    ws1 = wb.create_sheet("Сводка")
    ws1["A1"] = "Показатель"
    ws1["B1"] = "Значение"
    ws1["A1"].font = bold
    ws1["B1"].font = bold
    ws1["A2"] = "Всего документов"
    ws1["B2"] = overview.get("total_documents", 0)
    ws1["A3"] = "Документов сегодня (UTC)"
    ws1["B3"] = overview.get("documents_today", 0)
    ws1["A4"] = "Доля успешных, %"
    ws1["B4"] = overview.get("success_rate", 0)
    ws1["A5"] = "Среднее время обработки (с)"
    ws1["B5"] = overview.get("average_processing_time", "—")

    ws2 = wb.create_sheet("Статусы")
    ws2["A1"] = "Статус"
    ws2["B1"] = "Количество"
    ws2["A1"].font = bold
    ws2["B1"].font = bold
    r = 2
    for status, cnt in (overview.get("status_distribution") or {}).items():
        ws2.cell(row=r, column=1, value=status)
        ws2.cell(row=r, column=2, value=cnt)
        r += 1

    ws3 = wb.create_sheet("Подлинность")
    ws3["A1"] = "Статус"
    ws3["B1"] = "Количество"
    ws3["A1"].font = bold
    ws3["B1"].font = bold
    r = 2
    for status, cnt in (overview.get("authenticity_distribution") or {}).items():
        ws3.cell(row=r, column=1, value=status)
        ws3.cell(row=r, column=2, value=cnt)
        r += 1

    ws4 = wb.create_sheet("Топ банков")
    ws4["A1"] = "Банк"
    ws4["B1"] = "Документов"
    ws4["A1"].font = bold
    ws4["B1"].font = bold
    r = 2
    for item in overview.get("top_banks") or []:
        ws4.cell(row=r, column=1, value=item.get("bank_name"))
        ws4.cell(row=r, column=2, value=item.get("count"))
        r += 1

    ws5 = wb.create_sheet("По дням")
    ws5["A1"] = "Дата"
    ws5["B1"] = "Документов"
    ws5["A1"].font = bold
    ws5["B1"].font = bold
    r = 2
    for pt in trends.get("time_series") or []:
        ws5.cell(row=r, column=1, value=pt.get("date"))
        ws5.cell(row=r, column=2, value=pt.get("count"))
        r += 1

    ws6 = wb.create_sheet("Банки детально")
    ws6["A1"] = "Банк"
    ws6["B1"] = "Документов"
    ws6["C1"] = "Доля подлинных, %"
    ws6["D1"] = "Средняя уверенность"
    for c in range(1, 5):
        ws6.cell(row=1, column=c).font = bold
    r = 2
    for b in banks.get("banks") or []:
        ws6.cell(row=r, column=1, value=b.get("bank_name"))
        ws6.cell(row=r, column=2, value=b.get("document_count"))
        ws6.cell(row=r, column=3, value=b.get("authenticity_rate"))
        ws6.cell(row=r, column=4, value=b.get("average_confidence"))
        r += 1

    wb.save(path)
