"""Сравнение первой страницы чека с эталонными PDF (phash + SSIM), evidence для пайплайна."""
from __future__ import annotations

import logging
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image
from skimage.metrics import structural_similarity as ssim_metric
from sqlalchemy.orm import Session, joinedload

from src.models.reference_receipt_template import ReferenceReceiptTemplate
from src.verification.perceptual_hash import (
    compute_dhash_from_path,
    phash_hamming_distance,
)
from src.verification.pdf_page_raster import render_pdf_first_page_png

logger = logging.getLogger(__name__)

_LETTERBOX = 256


def _letterbox_gray_u8(path: Path, size: int = _LETTERBOX) -> np.ndarray | None:
    """RGB/L → квадрат size×size grayscale uint8."""
    try:
        with Image.open(path) as im:
            im = im.convert("L")
            w, h = im.size
            if w < 1 or h < 1:
                return None
            scale = min(size / w, size / h)
            nw, nh = max(1, int(w * scale)), max(1, int(h * scale))
            im = im.resize((nw, nh), Image.Resampling.LANCZOS)
            canvas = Image.new("L", (size, size), color=255)
            ox, oy = (size - nw) // 2, (size - nh) // 2
            canvas.paste(im, (ox, oy))
            return np.asarray(canvas, dtype=np.uint8)
    except Exception:
        return None


def _compare_pages(
    doc_png: Path,
    ref_png: Path,
    phash_max_norm: int,
    w_phash: float,
    w_ssim: float,
) -> dict[str, Any]:
    out: dict[str, Any] = {"phash_dist": None, "ssim": None, "combined_score": None}
    d1 = compute_dhash_from_path(doc_png)
    d2 = compute_dhash_from_path(ref_png)
    dist = phash_hamming_distance(d1, d2) if d1 and d2 else None
    out["phash_dist"] = dist
    s_phash = 0.0
    if dist is not None and phash_max_norm > 0:
        s_phash = max(0.0, 1.0 - min(1.0, float(dist) / float(phash_max_norm)))
    a = _letterbox_gray_u8(doc_png)
    b = _letterbox_gray_u8(ref_png)
    s_ssim = 0.0
    if a is not None and b is not None and a.shape == b.shape:
        try:
            s_ssim = float(ssim_metric(a, b, data_range=255))
        except Exception:
            s_ssim = 0.0
    out["ssim"] = round(s_ssim, 4)
    score = float(w_phash) * s_phash + float(w_ssim) * s_ssim
    out["combined_score"] = round(score, 4)
    return out


def collect_page0_rois_for_fusion(template: ReferenceReceiptTemplate) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for r in template.rois or []:
        if int(r.page_index or 0) != 0:
            continue
        rows.append(
            {
                "page_index": int(r.page_index or 0),
                "x0": float(r.x0),
                "y0": float(r.y0),
                "x1": float(r.x1),
                "y1": float(r.y1),
                "roi_type": str(r.roi_type or "custom"),
                "label": r.label,
            }
        )
    return rows


def build_roi_fusion_boost(
    height: int, width: int, rois: list[dict[str, Any]], page_index: int = 0
) -> np.ndarray | None:
    """H×W float32 [0,1] — буст в зонах ROI (страница page_index)."""
    if height < 2 or width < 2 or not rois:
        return None
    acc = np.zeros((height, width), dtype=np.float32)
    for r in rois:
        if int(r.get("page_index", 0)) != page_index:
            continue
        try:
            x0 = int(float(r["x0"]) * width)
            y0 = int(float(r["y0"]) * height)
            x1 = int(float(r["x1"]) * width)
            y1 = int(float(r["y1"]) * height)
        except (KeyError, TypeError, ValueError):
            continue
        x0, x1 = max(0, min(x0, x1)), min(width, max(x0, x1))
        y0, y1 = max(0, min(y0, y1)), min(height, max(y0, y1))
        if x1 <= x0 or y1 <= y0:
            continue
        acc[y0:y1, x0:x1] = 1.0
    if float(acc.max()) <= 0:
        return None
    return acc


def match_bank_reference_templates(
    db: Session,
    storage_root: Path,
    bank_key: str,
    document_page_png: Path | None,
    *,
    max_templates: int,
    w_phash: float,
    w_ssim: float,
    phash_max_norm: int,
    layout_score_threshold: float,
) -> dict[str, Any]:
    """
    Возвращает блок evidence['reference_template'] (schema_version=1).
    """
    base: dict[str, Any] = {
        "schema_version": 1,
        "skipped": True,
        "bank_key": bank_key,
    }
    if not bank_key or bank_key == "Неизвестно":
        base["skip_reason"] = "unknown_bank"
        return base
    if document_page_png is None or not document_page_png.is_file():
        base["skip_reason"] = "no_document_raster"
        return base

    q = (
        db.query(ReferenceReceiptTemplate)
        .options(joinedload(ReferenceReceiptTemplate.rois))
        .filter(
            ReferenceReceiptTemplate.bank_key == bank_key,
            ReferenceReceiptTemplate.is_active.is_(True),
        )
        .order_by(ReferenceReceiptTemplate.updated_at.desc())
        .limit(max(1, int(max_templates)))
    )
    templates = q.all()
    if not templates:
        base["skip_reason"] = "templates_not_configured"
        return base

    per: list[dict[str, Any]] = []
    best: tuple[float, ReferenceReceiptTemplate | None, dict[str, Any]] = (-1.0, None, {})

    for tpl in templates:
        rel = (tpl.storage_key or "").strip().lstrip("/")
        ref_path = storage_root / rel
        if not ref_path.is_file():
            per.append(
                {
                    "template_id": tpl.id,
                    "display_name": tpl.display_name,
                    "error": "file_missing",
                }
            )
            continue
        tmp_ref: Path | None = None
        try:
            if ref_path.suffix.lower() == ".pdf":
                tmp_ref = render_pdf_first_page_png(ref_path)
            else:
                tmp_ref = ref_path
            if tmp_ref is None or not tmp_ref.is_file():
                per.append({"template_id": tpl.id, "error": "raster_failed"})
                continue
            metrics = _compare_pages(
                document_page_png,
                tmp_ref,
                phash_max_norm=phash_max_norm,
                w_phash=w_phash,
                w_ssim=w_ssim,
            )
            row = {
                "template_id": tpl.id,
                "display_name": tpl.display_name,
                "metrics": metrics,
            }
            per.append(row)
            sc = float(metrics.get("combined_score") or 0.0)
            if sc > best[0]:
                best = (sc, tpl, metrics)
        except Exception as e:
            logger.warning("Template match failed id=%s: %s", tpl.id, e)
            per.append({"template_id": tpl.id, "error": "match_exception"})
        finally:
            if tmp_ref is not None and tmp_ref != ref_path:
                try:
                    if tmp_ref.exists():
                        tmp_ref.unlink()
                except OSError:
                    pass

    best_score, best_tpl, best_metrics = best
    out = {
        "schema_version": 1,
        "skipped": False,
        "bank_key": bank_key,
        "template_layout_score": round(best_score, 4),
        "per_template": per,
        "layout_consistent_with_reference": best_score >= float(layout_score_threshold),
    }
    if best_tpl is not None:
        out["best_template_id"] = best_tpl.id
        out["best_metrics"] = best_metrics
        out["rois_for_fusion"] = collect_page0_rois_for_fusion(best_tpl)
    else:
        out["best_template_id"] = None
        out["rois_for_fusion"] = []
    return out
