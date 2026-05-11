"""Оформленный PDF-отчёт аналитики для администраторов (не табличный Excel)."""
from __future__ import annotations

import os
from collections import defaultdict
from datetime import date, datetime
from pathlib import Path
from typing import Any
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import cm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, PageBreak

from reportlab.graphics.charts.barcharts import VerticalBarChart
from reportlab.graphics.shapes import Drawing

_DOCUMENT_STATUS_RU: dict[str, str] = {
    "pending": "Ожидает",
    "processing": "Обрабатывается",
    "completed": "Завершён",
    "failed": "Ошибка",
}

_AUTHENTICITY_RU: dict[str, str] = {
    "authentic": "Подлинный",
    "suspicious": "Подозрительный",
    "fake": "Поддельный",
}

_MAX_BAR_CATEGORIES = 40
_WEEKLY_AGGREGATION_THRESHOLD_DAYS = 90


def _project_root() -> Path:
    return Path(__file__).resolve().parents[2]


def resolve_cyrillic_font_path() -> Path:
    """Путь к TTF с кириллицей: env, bundled DejaVu, типичные системные пути."""
    candidates: list[Path] = []
    env = os.environ.get("ANALYTICS_REPORT_FONT_PATH")
    if env:
        candidates.append(Path(env).expanduser())
    candidates.append(_project_root() / "assets" / "fonts" / "DejaVuSans.ttf")
    candidates.extend(
        [
            Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
            Path("/usr/local/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
            Path("/Library/Fonts/DejaVuSans.ttf"),
            Path("/System/Library/Fonts/Supplemental/Arial Unicode.ttf"),
        ]
    )
    for p in candidates:
        if p.is_file():
            return p
    raise FileNotFoundError(
        "Не найден TTF-шрифт с кириллицей для PDF. Установите fonts-dejavu, "
        "положите DejaVuSans.ttf в assets/fonts/ или задайте ANALYTICS_REPORT_FONT_PATH."
    )


def _register_font() -> str:
    name = "AnalyticsReportSans"
    path = resolve_cyrillic_font_path()
    if name not in pdfmetrics.getRegisteredFontNames():
        pdfmetrics.registerFont(TTFont(name, str(path)))
    return name


def _pct(part: int, total: int) -> float:
    if total <= 0:
        return 0.0
    return round(100.0 * part / total, 1)


def _distribution_lines(dist: dict[str, int], total: int, ru_map: dict[str, str]) -> list[str]:
    lines: list[str] = []
    for key, cnt in sorted(dist.items(), key=lambda x: (-x[1], x[0])):
        label = ru_map.get(key, key)
        p = _pct(cnt, total)
        lines.append(f"{label} — {cnt} ({p}%)")
    return lines


def _prepare_chart_series(
    time_series: list[dict[str, Any]],
) -> tuple[list[str], list[float], str]:
    """Подписи категорий, значения, примечание (дневная или недельная агрегация)."""
    if not time_series:
        return [], [], ""

    n = len(time_series)
    note = ""
    series = time_series
    if n > _WEEKLY_AGGREGATION_THRESHOLD_DAYS:
        buckets: dict[tuple[int, int], int] = defaultdict(int)
        for pt in time_series:
            d = date.fromisoformat(str(pt["date"]))
            iy, iw, _ = d.isocalendar()
            buckets[(iy, iw)] += int(pt.get("count") or 0)
        keys = sorted(buckets.keys())
        series = [
            {"date": f"{y}-W{w:02d}", "count": buckets[(y, w)]}
            for y, w in keys
        ]
        note = (
            f"На графике недельные суммы (дней в ряду было {n} > "
            f"{_WEEKLY_AGGREGATION_THRESHOLD_DAYS})."
        )

    if len(series) > _MAX_BAR_CATEGORIES:
        series = series[-_MAX_BAR_CATEGORIES:]
        note = (note + " " if note else "") + (
            f"Показаны последние {_MAX_BAR_CATEGORIES} интервалов."
        )

    labels = [str(pt["date"]) for pt in series]
    values = [float(pt.get("count") or 0) for pt in series]
    return labels, values, note.strip()


def _trend_summary(time_series: list[dict[str, Any]]) -> str:
    if not time_series:
        return "За выбранный период нет точек ряда по дням."
    counts = [int(pt.get("count") or 0) for pt in time_series]
    total = sum(counts)
    n = len(counts)
    avg = round(total / n, 2) if n else 0.0
    mx = max(counts)
    mn = min(counts)
    i_max = counts.index(mx)
    i_min = counts.index(mn)
    d_max = time_series[i_max]["date"]
    d_min = time_series[i_min]["date"]
    return (
        f"Всего за интервал: {total} документов по {n} дням; в среднем {avg} в день. "
        f"Максимум: {mx} ({d_max}), минимум: {mn} ({d_min})."
    )


def _build_bar_chart_drawing(labels: list[str], values: list[float], font_name: str) -> Drawing:
    w, h = 460, 240
    drawing = Drawing(w, h)
    chart = VerticalBarChart()
    chart.x = 35
    chart.y = 45
    chart.height = 150
    chart.width = max(120, min(400, 8 * len(labels) + 40))
    chart.data = [values]
    chart.categoryAxis.categoryNames = labels
    chart.categoryAxis.labels.angle = 55
    chart.categoryAxis.labels.boxAnchor = "e"
    chart.categoryAxis.labels.fontName = font_name
    chart.categoryAxis.labels.fontSize = 7
    chart.bars[0].fillColor = colors.HexColor("#3b82f6")
    chart.valueAxis.labels.fontName = font_name
    chart.valueAxis.labels.fontSize = 8
    chart.valueAxis.valueMin = 0
    drawing.add(chart)
    return drawing


def write_admin_analytics_report_pdf(
    output_dir: Path,
    meta: dict[str, Any],
    overview: dict[str, Any],
    trends: dict[str, Any],
    banks: dict[str, Any],
) -> tuple[Path, str]:
    output_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
    path = output_dir / f"analytics_report_{stamp}.pdf"

    font = _register_font()
    title_style = ParagraphStyle(
        name="ReportTitle",
        fontName=font,
        fontSize=20,
        leading=26,
        alignment=TA_CENTER,
        spaceAfter=16,
        textColor=colors.HexColor("#0f172a"),
    )
    h1_style = ParagraphStyle(
        name="ReportH1",
        fontName=font,
        fontSize=14,
        leading=18,
        spaceBefore=14,
        spaceAfter=8,
        textColor=colors.HexColor("#1e3a5f"),
    )
    body_style = ParagraphStyle(
        name="ReportBody",
        fontName=font,
        fontSize=10,
        leading=14,
        alignment=TA_JUSTIFY,
        spaceAfter=6,
    )
    small_style = ParagraphStyle(
        name="ReportSmall",
        parent=body_style,
        fontSize=9,
        textColor=colors.HexColor("#475569"),
    )

    story: list[Any] = []
    story.append(Paragraph(escape("Аналитика по документам"), title_style))
    story.append(
        Paragraph(
            escape(
                f"Сформировано (UTC): {meta.get('generated_at_utc', '—')} · "
                f"Администратор: {meta.get('admin_email') or '—'}"
            ),
            small_style,
        )
    )
    story.append(Spacer(1, 0.4 * cm))

    period_human = meta.get("date_range_label") or (
        f"{meta.get('date_from')} — {meta.get('date_to')}"
    )
    company_line = "Все компании"
    cid = meta.get("company_id")
    if cid not in (None, "all"):
        cname = meta.get("company_name") or ""
        company_line = f"Компания: {cname} (id {cid})" if cname else f"Компания id {cid}"

    story.append(Paragraph(escape("Параметры выборки"), h1_style))
    story.append(Paragraph(escape(f"Период: {period_human}."), body_style))
    story.append(Paragraph(escape(company_line), body_style))
    story.append(
        Paragraph(
            escape(f"Метка периода в API: {meta.get('period_label', '—')}."),
            small_style,
        )
    )

    total_docs = int(overview.get("total_documents") or 0)
    story.append(Paragraph(escape("Ключевые показатели"), h1_style))
    story.append(
        Paragraph(
            escape(
                f"Всего документов в выборке: {total_docs}. "
                f"Сегодня (UTC): {overview.get('documents_today', 0)}. "
                f"Доля завершённых (успешность): {overview.get('success_rate', 0)}%. "
                f"Среднее время обработки (как в API): {overview.get('average_processing_time', '—')} с."
            ),
            body_style,
        )
    )

    status_dist = overview.get("status_distribution") or {}
    auth_dist = overview.get("authenticity_distribution") or {}

    story.append(Paragraph(escape("Распределение по статусам обработки"), h1_style))
    if not status_dist:
        story.append(Paragraph(escape("Нет данных."), body_style))
    else:
        for line in _distribution_lines(status_dist, total_docs, _DOCUMENT_STATUS_RU):
            story.append(Paragraph(escape(f"• {line}"), body_style))

    story.append(Paragraph(escape("Распределение по подлинности"), h1_style))
    auth_total = sum(auth_dist.values()) if auth_dist else 0
    if not auth_dist:
        story.append(Paragraph(escape("Нет данных (статусы подлинности не заполнены)."), body_style))
    else:
        for line in _distribution_lines(auth_dist, auth_total, _AUTHENTICITY_RU):
            story.append(Paragraph(escape(f"• {line}"), body_style))

    ts = list(trends.get("time_series") or [])
    story.append(Paragraph(escape("Динамика загрузки документов"), h1_style))
    story.append(Paragraph(escape(_trend_summary(ts)), body_style))
    labels, values, chart_note = _prepare_chart_series(ts)
    if chart_note:
        story.append(Paragraph(escape(chart_note), small_style))
    if labels and values and max(values) > 0:
        story.append(Spacer(1, 0.2 * cm))
        story.append(_build_bar_chart_drawing(labels, values, font))
    elif labels:
        story.append(Paragraph(escape("Все дни с нулевой загрузкой."), small_style))

    bank_list = list(banks.get("banks") or [])
    total_banks = banks.get("total_banks", len(bank_list))
    story.append(PageBreak())
    story.append(Paragraph(escape("Банки (детальная статистика)"), h1_style))
    story.append(
        Paragraph(
            escape(
                f"Уникальных банков с извлечённым названием: {total_banks}. "
                f"Ниже — до {len(bank_list)} записей в порядке убывания числа документов."
            ),
            body_style,
        )
    )
    for i, b in enumerate(bank_list, start=1):
        name = escape(str(b.get("bank_name") or "—"))
        cnt = b.get("document_count", 0)
        ar = b.get("authenticity_rate", 0)
        conf = b.get("average_confidence", 0)
        story.append(
            Paragraph(
                f"{i}. <b>{name}</b> — документов: {cnt}; "
                f"доля подлинных: {ar}%; средняя уверенность: {conf}.",
                body_style,
            )
        )

    doc = SimpleDocTemplate(
        str(path),
        pagesize=A4,
        leftMargin=1.8 * cm,
        rightMargin=1.8 * cm,
        topMargin=1.5 * cm,
        bottomMargin=1.5 * cm,
        title="Аналитика по документам",
    )
    doc.build(story)
    return path, "application/pdf"
