"""Визуальные и структурные эвристики → коды FAKE_PROOF и подтипы."""
from __future__ import annotations

from typing import Any

from src.verification.verdict_registry import VerdictCode
from src.verification.visual_config import (
    get_font_count_threshold,
    get_layout_complexity_threshold,
    get_raster_brightness_threshold,
)


def collect_visual_verdicts(
    parsed: dict[str, Any],
    raster_meta: dict[str, Any] | None = None,
) -> tuple[list[str], dict[str, Any]]:
    """
    Анализирует security_data, structure_data, image_data из AdvancedCheckParser.
    Опционально raster_meta — метрики с единого растра первой страницы (яркость и т.д.).

    Возвращает (коды вердиктов, фрагмент evidence.visual).
    """
    verdicts: list[str] = []
    notes: dict[str, Any] = {
        "thresholds": {
            "font_count": get_font_count_threshold(),
            "layout_complexity": get_layout_complexity_threshold(),
            "raster_brightness": get_raster_brightness_threshold(),
        }
    }

    security = parsed.get("security_data") or {}
    structure = parsed.get("structure_data") or {}
    image_data = parsed.get("image_data") or {}

    if structure.get("error"):
        verdicts.append(VerdictCode.WRONG_BYTES.value)
        notes["structure_error"] = structure.get("error")

    if security.get("suspicious_content"):
        verdicts.append(VerdictCode.FAKE_PROOF_MODIFIED.value)
        notes["suspicious_content"] = True
    if security.get("suspicious_structure"):
        verdicts.append(VerdictCode.WRONG_BYTES.value)
        notes["suspicious_structure"] = True

    font_thr = get_font_count_threshold()
    layout_thr = get_layout_complexity_threshold()

    pages = structure.get("pages") or []
    if pages:
        max_layout = max((float(p.get("layout_complexity") or 0) for p in pages), default=0.0)
        max_fonts = max((len(p.get("fonts") or []) for p in pages), default=0)
        notes["max_layout_complexity"] = max_layout
        notes["max_distinct_fonts"] = max_fonts
        if max_fonts > font_thr:
            verdicts.append(VerdictCode.FAKE_PROOF_FONTS_NOT_MATCH.value)
        if max_layout > layout_thr:
            verdicts.append(VerdictCode.FAKE_PROOF_WRONG_LOGO_POSITION.value)

    # Яркость: приоритет у единого растра (тот же кадр, что ML/thumbnail)
    mean_brightness = None
    try:
        vf = (image_data.get("visual_features") or {}) if isinstance(image_data, dict) else {}
        mean_brightness = vf.get("mean_brightness")
    except Exception:
        pass
    if raster_meta is not None and raster_meta.get("mean_brightness") is not None:
        mean_brightness = raster_meta.get("mean_brightness")
        notes["mean_brightness_source"] = "unified_raster"
    elif mean_brightness is not None:
        notes["mean_brightness_source"] = "parser_image_data"

    bright_thr = get_raster_brightness_threshold()
    if mean_brightness is not None:
        notes["mean_brightness"] = float(mean_brightness)
        if float(mean_brightness) < bright_thr:
            notes["very_low_brightness"] = float(mean_brightness)

    # Родительский FAKE_PROOF, если есть любой подтип
    sub_fake = {
        VerdictCode.FAKE_PROOF_WRONG_METADATA.value,
        VerdictCode.FAKE_PROOF_MODIFIED.value,
        VerdictCode.FAKE_PROOF_FONTS_NOT_MATCH.value,
        VerdictCode.FAKE_PROOF_WRONG_LOGO_POSITION.value,
    }
    if sub_fake.intersection(set(verdicts)) and VerdictCode.FAKE_PROOF.value not in verdicts:
        verdicts.append(VerdictCode.FAKE_PROOF.value)

    out: dict[str, Any] = {"visual_notes": notes, "security_flags": {k: security.get(k) for k in security}}
    if raster_meta:
        out["unified_raster"] = dict(raster_meta)
    return verdicts, out
