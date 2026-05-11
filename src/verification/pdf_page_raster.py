"""Единый рендер первой страницы PDF для thumbnail, phash и визуального ML."""
from __future__ import annotations

import logging
import os
import tempfile
from pathlib import Path
from typing import Any

from src.verification.visual_config import get_visual_pdf_dpi

logger = logging.getLogger(__name__)


def render_pdf_first_page_png(pdf_path: Path, dpi: int | None = None) -> Path | None:
    """
    Рендерит первую страницу во временный PNG. Вызывающий код обязан удалить файл.

    Returns:
        Путь к временному файлу или None при ошибке / пустом документе.
    """
    dpi = dpi if dpi is not None else get_visual_pdf_dpi()
    pdf_path = Path(pdf_path)
    try:
        import fitz
    except ImportError:
        logger.warning("PyMuPDF not available for unified raster")
        return None

    try:
        doc = fitz.open(pdf_path)
        if len(doc) == 0:
            doc.close()
            return None
        page = doc[0]
        mat = fitz.Matrix(dpi / 72, dpi / 72)
        pix = page.get_pixmap(matrix=mat)
        fd, tmp = tempfile.mkstemp(suffix=".png", prefix="unified_pdf_page_")
        os.close(fd)
        out = Path(tmp)
        pix.save(str(out))
        doc.close()
        return out
    except Exception as e:
        logger.warning("Unified PDF raster failed for %s: %s", pdf_path, e)
        return None


def build_raster_metadata(image_path: Path | None) -> dict[str, Any] | None:
    """Метрики с единого растра (яркость, размер) для evidence и эвристик."""
    if not image_path or not image_path.is_file():
        return None
    try:
        import numpy as np
        from PIL import Image

        img = Image.open(image_path).convert("RGB")
        arr = np.asarray(img, dtype=np.float32)
        h, w = arr.shape[:2]
        return {
            "width": int(w),
            "height": int(h),
            "mean_brightness": float(arr.mean() / 255.0),
            "source": "unified_raster",
            "dpi_used": get_visual_pdf_dpi(),
        }
    except Exception as e:
        logger.debug("Raster metadata failed: %s", e)
        return None
