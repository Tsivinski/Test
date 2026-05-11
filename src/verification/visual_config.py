"""Пороги визуальных эвристик и ML — переопределяются через переменные окружения."""
from __future__ import annotations

import os

# Рендер первой страницы (согласованный DPI для thumbnail / phash / ML)
DEFAULT_VISUAL_PDF_DPI = 300


def get_visual_pdf_dpi() -> int:
    return int(os.environ.get("VISUAL_PDF_DPI", str(DEFAULT_VISUAL_PDF_DPI)))


# Эвристики structure_data (см. collect_visual_verdicts)
def get_font_count_threshold() -> int:
    return int(os.environ.get("VISUAL_FONT_COUNT_THRESHOLD", "14"))


def get_layout_complexity_threshold() -> float:
    return float(os.environ.get("VISUAL_LAYOUT_COMPLEXITY_THRESHOLD", "0.92"))


def get_raster_brightness_threshold() -> float:
    """mean_brightness 0..1; ниже — подозрительно тёмный рендер (только заметка в evidence)."""
    return float(os.environ.get("VISUAL_RASTER_BRIGHTNESS_THRESHOLD", "0.06"))


# Слияние ML с эвристиками (fake_risk = 1 - authenticity)
def get_ml_fake_align_threshold() -> float:
    """ML + хотя бы один визуальный подтип FAKE → добавить FAKE_PROOF."""
    return float(os.environ.get("VISUAL_ML_FAKE_ALIGN_THRESHOLD", "0.75"))


def get_ml_standalone_elevated_threshold() -> float:
    """Только ML, без эвристик: не добавляем FAKE, выставляем ml_layer.elevated_risk."""
    return float(os.environ.get("VISUAL_ML_STANDALONE_ELEVATED_THRESHOLD", "0.92"))


def get_ml_standalone_fake_min_risk() -> float | None:
    """
    Если задано (например 0.85): при fake_risk >= порога добавить FAKE_PROOF без визуальных эвристик.
    По умолчанию выключено (None).
    """
    raw = os.environ.get("VISUAL_ML_STANDALONE_FAKE_MIN")
    if raw is None or str(raw).strip() == "":
        return None
    return float(raw)


def get_ml_high_risk_fake_min() -> float | None:
    """
    Новый fake-порог (T_fake): при fake_risk >= порога и наличии support-сигналов
    добавляется FAKE_PROOF. Если не задан, используется legacy VISUAL_ML_STANDALONE_FAKE_MIN.
    """
    raw = os.environ.get("VISUAL_ML_HIGH_RISK_FAKE_MIN")
    if raw is not None and str(raw).strip() != "":
        return float(raw)
    return get_ml_standalone_fake_min_risk()


def get_ml_high_risk_suspicious_min() -> float | None:
    """
    Если задано: при fake_risk >= порога добавляем ML_HIGH_FAKE_RISK (suspicious-сигнал).
    По умолчанию выключено.
    """
    raw = os.environ.get("VISUAL_ML_HIGH_RISK_SUSPICIOUS_MIN")
    if raw is None or str(raw).strip() == "":
        return None
    return float(raw)


def get_ml_high_risk_requires_weak_signal() -> bool:
    """
    Guard для ML_HIGH_FAKE_RISK: требовать слабый дополнительный сигнал (по умолчанию да).
    """
    raw = os.environ.get("VISUAL_ML_HIGH_RISK_REQUIRES_WEAK_SIGNAL", "1").strip().lower()
    return raw not in ("0", "false", "no")


def get_ml_threshold_drift_warn_delta() -> float:
    """Порог (abs diff) для warning, если runtime standalone порог отличается от train-best."""
    return float(os.environ.get("VISUAL_ML_THRESHOLD_DRIFT_WARN_DELTA", "0.15"))


def get_ml_model_version() -> str:
    return os.environ.get("VISUAL_ML_MODEL_VERSION", "unset").strip() or "unset"
