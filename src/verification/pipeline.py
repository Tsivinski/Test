"""Оркестратор: ingest → parse → visual → metadata → semantic → dedup → fuse."""
from __future__ import annotations

import base64
import io
import re
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any
import math

from sqlalchemy.orm import Session

from src.models import Document
from src.models.enums import ProcessingStatus
from src.parsers.advanced_parser import AdvancedCheckParser
from src.services.image_processor import ImageProcessor
from src.services.pdf_processor import PDFProcessor
from src.services.file_storage import FileStorageService
from src.core.config import settings
from src.services.pdf_metadata_allowlist_cache import get_cached_pdf_metadata_allowlist_rules
from src.verification.perceptual_hash import DEFAULT_PHASH_MAX_HAMMING, phash_hamming_distance
from src.verification.verdict_registry import (
    HIGH_IMPACT_VERDICTS,
    VerdictCode,
    build_verdicts_payload,
    derive_authenticity_from_verdicts,
    normalize_legacy_verdict_message,
)
from src.verification.pdf_page_raster import build_raster_metadata, render_pdf_first_page_png
from src.verification.heatmap_semantic import build_semantic_saliency_map
from src.verification.reference_template_matching import (
    build_roi_fusion_boost,
    match_bank_reference_templates,
)
from src.verification.visual_forensics import collect_visual_verdicts
from src.verification.visual_ml import apply_visual_ml_fusion, merge_visual_ml_evidence
from src.services.ml_inference_counter import bump_model_version_inference_counter
from src.services.ws_progress_sync import notify_document_processing_sync

import logging

logger = logging.getLogger(__name__)

_SUCCESS_STATUS_RE = re.compile(
    r"(успешно|выполнен|зачислен|оплачен|подтвержд|success|completed|ok\b|успех)",
    re.I,
)
_FAIL_STATUS_RE = re.compile(
    r"(отклон|ошибк|не выполн|отмен|failed|error|отказ)",
    re.I,
)

_OVERLAY_MAX_SIDE = 1024
# Прозрачность маски: alpha = (s ** _OVERLAY_ALPHA_GAMMA) * _OVERLAY_ALPHA_MAX
_OVERLAY_ALPHA_GAMMA = 0.72
_OVERLAY_ALPHA_MAX = 200.0


def _jet_rgb_u8(s: Any) -> Any:
    import numpy as np

    s = np.clip(np.asarray(s, dtype=np.float32), 0.0, 1.0)
    r = np.clip(1.5 - np.abs(4.0 * s - 3.0), 0.0, 1.0)
    g = np.clip(1.5 - np.abs(4.0 * s - 2.0), 0.0, 1.0)
    b = np.clip(1.5 - np.abs(4.0 * s - 1.0), 0.0, 1.0)
    return (np.stack([r, g, b], axis=-1) * 255.0).astype(np.uint8)


def _saliency_to_rgba_u8(s: Any) -> Any:
    """Салентность [0,1] H×W → H×W×4 uint8 (JET + alpha), без «запекания» документа."""
    import numpy as np

    s = np.clip(np.asarray(s, dtype=np.float32), 0.0, 1.0)
    if s.ndim != 2 or float(np.nanmax(s)) <= 1e-9:
        return None
    rgb = _jet_rgb_u8(s)
    a = np.power(s, _OVERLAY_ALPHA_GAMMA) * _OVERLAY_ALPHA_MAX
    a_u8 = np.clip(a, 0.0, 255.0).astype(np.uint8)
    return np.dstack([rgb, a_u8])


def _alpha_channel_to_saliency(alpha_u8: Any) -> Any:
    """Восстанавливает сальентность из альфы, закодированной в _saliency_to_rgba_u8."""
    import numpy as np

    a = np.clip(alpha_u8.astype(np.float32) / max(_OVERLAY_ALPHA_MAX, 1.0), 0.0, 1.0)
    return np.power(a, 1.0 / _OVERLAY_ALPHA_GAMMA)


def _data_url_png_dimensions(data_url: str | None) -> tuple[int, int] | None:
    """Размеры финального PNG overlay (после ресайза внутри _encode_attention_overlay_base64)."""
    if not isinstance(data_url, str) or not data_url.strip():
        return None
    try:
        from PIL import Image

        raw = data_url.strip()
        if raw.startswith("data:image"):
            raw = raw.split(",", 1)[-1]
        blob = base64.standard_b64decode(raw)
        with Image.open(io.BytesIO(blob)) as im:
            w, h = im.size
            if w < 1 or h < 1:
                return None
            return (int(w), int(h))
    except Exception:
        return None


def _encode_attention_overlay_base64(attention: Any) -> str | None:
    """H×W×3 (RGB heat) или H×W×4 (RGBA маска) → data:image/png;base64,... или None."""
    try:
        import numpy as np
        from PIL import Image

        arr = np.asarray(attention, dtype=float)
        if arr.ndim == 2:
            rgba = _saliency_to_rgba_u8(arr)
            if rgba is None:
                return None
            arr = rgba.astype(np.float32)
        if arr.ndim != 3 or arr.shape[2] < 3:
            return None
        h, w = int(arr.shape[0]), int(arr.shape[1])
        if h < 8 or w < 8 or h > 8192 or w > 8192:
            return None
        c = int(arr.shape[2])
        if c >= 4:
            rgb = arr[:, :, :3]
            a = arr[:, :, 3]
            if np.nanmax(rgb) <= 1.0 + 1e-6:
                rgb_u8 = (np.clip(rgb, 0.0, 1.0) * 255.0).astype(np.uint8)
            else:
                rgb_u8 = np.clip(rgb, 0.0, 255.0).astype(np.uint8)
            if np.nanmax(a) <= 1.0 + 1e-6:
                a_u8 = (np.clip(a, 0.0, 1.0) * 255.0).astype(np.uint8)
            else:
                a_u8 = np.clip(a, 0.0, 255.0).astype(np.uint8)
            img = Image.fromarray(np.dstack([rgb_u8, a_u8]), mode="RGBA")
        else:
            rgb = arr[:, :, :3]
            if np.nanmax(rgb) <= 1.0 + 1e-6:
                rgb_u8 = (np.clip(rgb, 0.0, 1.0) * 255.0).astype(np.uint8)
            else:
                rgb_u8 = np.clip(rgb, 0.0, 255.0).astype(np.uint8)
            # Legacy RGB heat без альфы: интенсивность из яркости (не идеально для старых composite).
            s = np.clip(rgb_u8.astype(np.float32).max(axis=2) / 255.0, 0.0, 1.0)
            a_u8 = (np.power(s, _OVERLAY_ALPHA_GAMMA) * _OVERLAY_ALPHA_MAX).astype(np.uint8)
            img = Image.fromarray(np.dstack([rgb_u8, a_u8]), mode="RGBA")
        side = max(h, w)
        if side > _OVERLAY_MAX_SIDE:
            scale = _OVERLAY_MAX_SIDE / float(side)
            nw, nh = max(1, int(w * scale)), max(1, int(h * scale))
            img = img.resize((nw, nh), Image.Resampling.LANCZOS)
        buf = io.BytesIO()
        img.save(buf, format="PNG", optimize=True)
        b64 = base64.standard_b64encode(buf.getvalue()).decode("ascii")
        return f"data:image/png;base64,{b64}"
    except Exception:
        return None


def _build_raster_overlay_base64(raster_path: Path | None) -> str | None:
    """Fallback: салентность по градиенту яркости (без центр-байаса), только маска RGBA."""
    if raster_path is None or not raster_path.is_file():
        return None
    try:
        import numpy as np
        from PIL import Image

        rgb = np.asarray(Image.open(raster_path).convert("RGB"), dtype=np.float32)
        if rgb.ndim != 3 or rgb.shape[2] != 3:
            return None
        gray = rgb.mean(axis=2)
        gy, gx = np.gradient(gray)
        mag = np.sqrt(gx * gx + gy * gy)
        max_mag = float(np.max(mag)) if float(np.max(mag)) > 0 else 1.0
        s = np.clip(mag / max_mag, 0.0, 1.0)
        rgba = _saliency_to_rgba_u8(s)
        if rgba is None:
            return None
        return _encode_attention_overlay_base64(rgba)
    except Exception:
        return None


def _decode_overlay_base64(data_url: str | None) -> Any:
    try:
        import numpy as np
        from PIL import Image

        if not isinstance(data_url, str) or not data_url.strip():
            return None
        raw = data_url.strip()
        if raw.startswith("data:image"):
            raw = raw.split(",", 1)[-1]
        blob = base64.standard_b64decode(raw)
        img = Image.open(io.BytesIO(blob)).convert("RGBA")
        return np.asarray(img, dtype=np.uint8)
    except Exception:
        return None


def _blend_overlays_base64(primary: str | None, secondary: str | None, alpha: float = 0.65) -> str | None:
    """Смешивание двух RGBA-масок по восстановленной салентности, затем одна JET+alpha."""
    try:
        import numpy as np
        from PIL import Image, ImageFilter

        a = _decode_overlay_base64(primary)
        b = _decode_overlay_base64(secondary)
        if a is None:
            return secondary
        if b is None:
            return primary
        if a.shape != b.shape or a.ndim != 3 or a.shape[2] != 4:
            return primary
        if b.ndim != 3 or b.shape[2] != 4:
            return primary
        sa = _alpha_channel_to_saliency(a[:, :, 3])
        sb = _alpha_channel_to_saliency(b[:, :, 3])
        sm = np.clip(float(alpha) * sa + (1.0 - float(alpha)) * sb, 0.0, 1.0)
        sm = np.asarray(
            Image.fromarray((sm * 255.0).astype(np.uint8)).filter(ImageFilter.GaussianBlur(radius=2.0)),
            dtype=np.float32,
        ) / 255.0
        if float(np.max(sm)) > 0:
            sm = sm / float(np.max(sm))
        rgba = _saliency_to_rgba_u8(sm)
        if rgba is None:
            return primary
        return _encode_attention_overlay_base64(rgba)
    except Exception:
        return primary or secondary


HEATMAP_LEGEND_NOTE_RU = (
    "Цвет и яркость маски показывают относительную силу сигнала внимания внутри этого чека "
    "(нормализация по документу), а не юридический вердикт или «уровень риска»."
)


def _build_semantic_overlay_base64(
    parsed: dict[str, Any],
    raster_path: Path | None,
    roi_fusion_boost: Any | None = None,
) -> tuple[str | None, dict[str, Any]]:
    """Подсветка по OCR/реквизитам + печати: салентность через heatmap_semantic, затем RGBA."""
    empty_stats: dict[str, Any] = {}
    if raster_path is None or not raster_path.is_file():
        return None, empty_stats
    try:
        from PIL import Image

        with Image.open(raster_path) as im0:
            w, h = im0.size
        sal, stats = build_semantic_saliency_map(
            parsed,
            w,
            h,
            raster_path=raster_path,
            enable_roi_fusion=settings.ENABLE_ROI_HEATMAP_FUSION,
            roi_fusion_boost=roi_fusion_boost,
        )
        if sal is None:
            return None, stats
        rgba = _saliency_to_rgba_u8(sal)
        if rgba is None:
            return None, stats
        return _encode_attention_overlay_base64(rgba), stats
    except Exception:
        return None, empty_stats


class CheckVerificationPipeline:
    def __init__(self, db: Session, storage_root: Path | None = None):
        self.db = db
        self.storage_root = storage_root or FileStorageService().storage_root
        self.parser = AdvancedCheckParser()
        self.pdf_processor = PDFProcessor()
        self.image_processor = ImageProcessor()

    def _finalize_processing_timing(self, document: Document) -> None:
        """Заполняет processing_completed_at и processing_time_ms от processing_started_at."""
        if document.processing_started_at is None:
            return
        now = datetime.utcnow()
        document.processing_completed_at = now
        total_ms = (now - document.processing_started_at).total_seconds() * 1000.0
        document.processing_time_ms = int(max(0.0, min(total_ms, 86_400_000.0)))

    def run(self, document: Document, file_path: Path) -> Document:
        document.status = ProcessingStatus.PROCESSING.value
        if document.processing_started_at is None:
            document.processing_started_at = datetime.utcnow()
        document.processing_completed_at = None
        document.processing_time_ms = None
        self.db.commit()
        notify_document_processing_sync(document.document_id, 8, "start")

        evidence: dict[str, Any] = {
            "ingest": {},
            "parse": {},
            "visual": {},
            "metadata": {},
            "semantic": {},
            "duplicate": {},
        }
        verdicts: list[str] = []
        unified_png: Path | None = None

        try:
            # --- Ingest ---
            if not file_path.is_file():
                verdicts.append(VerdictCode.UNKNOWN_FILE.value)
                evidence["ingest"]["error"] = "file_missing"
            else:
                suf = file_path.suffix.lower()
                if suf != ".pdf":
                    verdicts.append(VerdictCode.UNKNOWN_FILE.value)
                    evidence["ingest"]["reason"] = "verification_requires_pdf"
                evidence["ingest"]["suffix"] = suf
                evidence["ingest"]["size_bytes"] = file_path.stat().st_size

            parsed: dict[str, Any] = {}
            parse_blocked = VerdictCode.UNKNOWN_FILE.value in verdicts
            if not parse_blocked:
                parsed = self._parse_file(document, file_path, evidence)

            notify_document_processing_sync(document.document_id, 32, "parse")

            if parsed.get("error"):
                verdicts.append(VerdictCode.WRONG_BYTES.value)
                evidence["parse"]["parser_error"] = parsed["error"]

            if file_path.is_file() and file_path.suffix.lower() == ".pdf":
                unified_png = render_pdf_first_page_png(file_path)

            if (
                settings.ENABLE_REFERENCE_TEMPLATE_LAYOUT
                and parsed
                and not parsed.get("error")
            ):
                evidence["reference_template"] = match_bank_reference_templates(
                    self.db,
                    self.storage_root,
                    str(parsed.get("bank") or "Неизвестно"),
                    unified_png,
                    max_templates=settings.REFERENCE_TEMPLATE_MAX_N,
                    w_phash=settings.REFERENCE_TEMPLATE_W_PHASH,
                    w_ssim=settings.REFERENCE_TEMPLATE_W_SSIM,
                    phash_max_norm=settings.REFERENCE_TEMPLATE_PHASH_MAX_NORM,
                    layout_score_threshold=settings.REFERENCE_TEMPLATE_LAYOUT_SCORE_THRESHOLD,
                )

            # Превью + перцептивный хеш (тот же единый растр, что для ML/яркости)
            self._ensure_thumbnail_and_phash(document, file_path, unified_page_path=unified_png)

            notify_document_processing_sync(document.document_id, 48, "raster")

            # --- Visual / structure (только если есть parse) ---
            if parsed and not parsed.get("error"):
                rmeta = build_raster_metadata(unified_png)
                v_vis, ev_vis = collect_visual_verdicts(parsed, raster_meta=rmeta)
                ev_vis = merge_visual_ml_evidence(
                    ev_vis, raster_path=unified_png, file_path=file_path
                )
                verdicts.extend(v_vis)
                verdicts = apply_visual_ml_fusion(verdicts, ev_vis)
                bump_model_version_inference_counter(self.db, ev_vis.get("ml_layer"))
                evidence["visual"] = ev_vis

            notify_document_processing_sync(document.document_id, 58, "visual")

            # --- Metadata / security flags ---
            if parsed and not parsed.get("error"):
                v_meta, ev_meta = self._metadata_stage(parsed)
                verdicts.extend(v_meta)
                evidence["metadata"] = ev_meta

            notify_document_processing_sync(document.document_id, 68, "metadata")

            # --- Semantic ---
            if parsed and not parsed.get("error"):
                v_sem, ev_sem = self._semantic_stage(parsed)
                verdicts.extend(v_sem)
                evidence["semantic"] = ev_sem

            notify_document_processing_sync(document.document_id, 78, "semantic")

            # --- Duplicate ---
            v_dup, ev_dup = self._duplicate_stage(document)
            verdicts.extend(v_dup)
            evidence["duplicate"] = ev_dup

            verdicts = self._fuse_verdicts(verdicts)

            notify_document_processing_sync(document.document_id, 90, "persist")

            self._persist_document(document, parsed, verdicts, evidence, file_path, unified_png)
            notify_document_processing_sync(document.document_id, 100, "done")

        except Exception as e:
            logger.exception("Verification failed for %s", document.document_id)
            document.status = ProcessingStatus.FAILED.value
            document.error_message = str(e)
            self._finalize_processing_timing(document)
            self.db.commit()
            raise
        finally:
            if unified_png is not None:
                try:
                    if unified_png.exists():
                        unified_png.unlink()
                except OSError:
                    pass

        return document

    def _parse_file(
        self, document: Document, file_path: Path, evidence: dict[str, Any]
    ) -> dict[str, Any]:
        if file_path.suffix.lower() != ".pdf":
            evidence["parse"]["source"] = "skipped_not_pdf"
            return {"error": "not_pdf"}
        data = self.parser.extract_all_data(
            str(file_path),
            parser_context={
                "pdf_metadata_allowlist": list(
                    get_cached_pdf_metadata_allowlist_rules()
                ),
            },
        )
        evidence["parse"]["source"] = "advanced_parser_pdf"
        return data

    def _metadata_stage(self, parsed: dict[str, Any]) -> tuple[list[str], dict[str, Any]]:
        verdicts: list[str] = []
        ev: dict[str, Any] = {"metadata": parsed.get("metadata"), "flags": []}
        sec = parsed.get("security_data") or {}
        meta = parsed.get("metadata") or {}
        producer_stripped = (meta.get("producer") or "").strip()
        suspicious_meta = bool(sec.get("suspicious_metadata"))
        suspicious_prod = bool(sec.get("suspicious_producer"))

        # Раздельно: producer/creator vs прочие аномалии метаданных (даты и т.д.), чтобы не терять вердикты.
        if suspicious_prod:
            code = VerdictCode.UNKNOWN_PRODUCER.value
            if code not in verdicts:
                verdicts.append(code)
            ev["flags"].append("suspicious_producer")

        if not producer_stripped and (suspicious_meta or suspicious_prod):
            code = VerdictCode.UNKNOWN_PRODUCER.value
            if code not in verdicts:
                verdicts.append(code)
            ev["flags"].append("empty_producer")

        if suspicious_meta and producer_stripped:
            code = VerdictCode.FAKE_PROOF_WRONG_METADATA.value
            if code not in verdicts:
                verdicts.append(code)
            ev["flags"].append("metadata_tamper")

        for rf in sec.get("red_flags") or []:
            code = normalize_legacy_verdict_message(str(rf))
            if code and code not in verdicts:
                verdicts.append(code)
                ev["flags"].append({"red_flag": rf, "code": code})

        return verdicts, ev

    def _semantic_stage(self, parsed: dict[str, Any]) -> tuple[list[str], dict[str, Any]]:
        verdicts: list[str] = []
        ev: dict[str, Any] = {}
        bank = parsed.get("bank") or "Неизвестно"
        amount = parsed.get("amount")
        dt = parsed.get("date")
        status_text = parsed.get("status") or ""
        full_text = (parsed.get("text_data") or {}).get("full_text") or ""

        if bank == "Неизвестно" and not amount and not dt and len(full_text) < 100:
            verdicts.append(VerdictCode.INCORRECT.value)

        if status_text:
            st = str(status_text).lower()
            if st == "failed" or (
                _FAIL_STATUS_RE.search(status_text) and not _SUCCESS_STATUS_RE.search(status_text)
            ):
                verdicts.append(VerdictCode.WRONG_STATUS.value)
            ev["status_text"] = status_text[:200]

        # Дата операции в далёком будущем
        op_date = self._parse_ru_date(str(dt) if dt else "")
        if op_date and op_date > date.today() and (op_date - date.today()).days > 1:
            verdicts.append(VerdictCode.DATE_NOT_MATCH.value)
            ev["future_operation_date"] = str(op_date)

        return verdicts, ev

    def _parse_ru_date(self, s: str) -> date | None:
        if not s:
            return None
        for fmt in ("%d.%m.%Y", "%d.%m.%y", "%Y-%m-%d"):
            try:
                return datetime.strptime(s.strip(), fmt).date()
            except ValueError:
                continue
        return None

    def _duplicate_stage(self, document: Document) -> tuple[list[str], dict[str, Any]]:
        ev: dict[str, Any] = {
            "file_hash": document.file_hash,
            "content_phash": document.content_phash,
            "phash_max_hamming": DEFAULT_PHASH_MAX_HAMMING,
            "perceptual_duplicate_business_rule": "disabled_exact_hash_only",
        }
        if document.file_hash:
            dup = (
                self.db.query(Document.document_id)
                .filter(
                    Document.company_id == document.company_id,
                    Document.file_hash == document.file_hash,
                    Document.document_id != document.document_id,
                )
                .first()
            )
            if dup:
                ev["match_kind"] = "exact"
                ev["matched_document_id"] = dup[0]
                return [VerdictCode.PROOF_EXISTS.value], ev

        # Perceptual duplicate detection remains diagnostic-only.
        if document.content_phash:
            rows = (
                self.db.query(Document.document_id, Document.content_phash)
                .filter(
                    Document.company_id == document.company_id,
                    Document.document_id != document.document_id,
                    Document.content_phash.isnot(None),
                )
                .all()
            )
            best_id: str | None = None
            best_dist: int | None = None
            for other_id, other_hash in rows:
                dist = phash_hamming_distance(document.content_phash, other_hash)
                if dist is None:
                    continue
                if dist <= DEFAULT_PHASH_MAX_HAMMING and (best_dist is None or dist < best_dist):
                    best_dist = dist
                    best_id = other_id
            if best_id is not None:
                ev["perceptual_match_kind"] = "perceptual"
                ev["perceptual_matched_document_id"] = best_id
                ev["perceptual_hamming_distance"] = best_dist

        return [], ev

    def _fuse_verdicts(self, verdicts: list[str]) -> list[str]:
        out: list[str] = []
        seen: set[str] = set()
        for v in verdicts:
            if v and v not in seen:
                seen.add(v)
                out.append(v)
        subs = {
            VerdictCode.FAKE_PROOF_WRONG_METADATA.value,
            VerdictCode.FAKE_PROOF_MODIFIED.value,
            VerdictCode.FAKE_PROOF_FONTS_NOT_MATCH.value,
            VerdictCode.FAKE_PROOF_WRONG_LOGO_POSITION.value,
        }
        if subs.intersection(set(out)) and VerdictCode.FAKE_PROOF.value not in out:
            out.append(VerdictCode.FAKE_PROOF.value)
        return sorted(out)

    def _ensure_thumbnail_and_phash(
        self,
        document: Document,
        file_path: Path,
        unified_page_path: Path | None = None,
    ) -> None:
        from src.verification.perceptual_hash import compute_dhash_from_path

        fs = FileStorageService()
        try:
            if file_path.suffix.lower() == ".pdf":
                first: Path | None = None
                delete_first = False
                if unified_page_path and unified_page_path.is_file():
                    first = unified_page_path
                else:
                    first = self.pdf_processor.get_first_page_as_image(file_path)
                    delete_first = first is not None
                if first:
                    ph = compute_dhash_from_path(first)
                    if ph:
                        document.content_phash = ph
                    thumb = fs.get_thumbnail_path(document.document_id, "thumbnail.jpg")
                    self.image_processor.create_thumbnail(first, thumb)
                    document.thumbnail_path = str(thumb.relative_to(fs.storage_root))
                    if delete_first:
                        first.unlink()
            elif file_path.suffix.lower() in (".png", ".jpg", ".jpeg"):
                thumb = fs.get_thumbnail_path(document.document_id, "thumbnail.jpg")
                self.image_processor.create_thumbnail(file_path, thumb)
                document.thumbnail_path = str(thumb.relative_to(fs.storage_root))
        except Exception as e:
            logger.warning("Thumbnail/phash skipped: %s", e)

    def _persist_document(
        self,
        document: Document,
        parsed: dict[str, Any],
        verdicts: list[str],
        evidence: dict[str, Any],
        file_path: Path,
        unified_raster_path: Path | None = None,
    ) -> None:
        # OCR / текст
        if parsed.get("text_data"):
            document.ocr_text = (parsed["text_data"].get("full_text") or "")[:500000] or document.ocr_text
        elif parsed.get("error"):
            pass

        bank = parsed.get("bank")
        if bank and bank != "Неизвестно":
            document.extracted_bank = str(bank)[:100]

        amt = parsed.get("amount")
        if amt is not None:
            try:
                s = str(amt).replace(",", ".").replace(" ", "").replace("\u00a0", "")
                document.extracted_amount = Decimal(s)
            except Exception:
                pass

        op_date = self._parse_ru_date(str(parsed.get("date") or ""))
        if op_date:
            document.extracted_date = op_date

        st = parsed.get("status")
        if st:
            document.extracted_payment_status = str(st)[:50]

        if parsed.get("receipt_number"):
            document.extracted_transaction_id = str(parsed.get("receipt_number"))[:100]

        document.metadata_analysis = document.metadata_analysis or {}
        if parsed.get("metadata"):
            document.metadata_analysis["pdf_metadata"] = parsed["metadata"]
        if parsed.get("file_hash"):
            document.metadata_analysis["content_file_hash"] = parsed["file_hash"]

        auth_status, auth_score = derive_authenticity_from_verdicts(verdicts)
        document.authenticity_status = auth_status
        document.authenticity_score = Decimal(str(round(auth_score, 4)))
        document.visual_analysis = evidence.get("visual")
        document.explainability_data = self._build_explainability_data(
            parsed=parsed,
            evidence=evidence,
            verdicts=verdicts,
            auth_score=auth_score,
            raster_path=unified_raster_path,
        )

        payload = build_verdicts_payload(verdicts, evidence, parsed=parsed)
        document.extraction_summary = payload
        document.authenticity_details = {
            "verdicts": verdicts,
            "high_impact": [v for v in verdicts if v in HIGH_IMPACT_VERDICTS],
        }

        self._finalize_processing_timing(document)
        document.status = ProcessingStatus.COMPLETED.value
        document.error_message = None
        self.db.commit()
        self.db.refresh(document)

    def _build_explainability_data(
        self,
        parsed: dict[str, Any],
        evidence: dict[str, Any],
        verdicts: list[str],
        auth_score: float,
        raster_path: Path | None = None,
    ) -> dict[str, Any]:
        regions: list[dict[str, Any]] = []
        source = "rules-only-fallback"
        attention_overlay_base64: str | None = None
        quality_metrics: dict[str, Any] = {"level": "fallback"}
        roi_boost = None
        if (
            settings.ENABLE_ROI_HEATMAP_FUSION
            and isinstance(evidence.get("reference_template"), dict)
        ):
            rt = evidence["reference_template"]
            rois = rt.get("rois_for_fusion") or []
            if raster_path and raster_path.is_file() and rois:
                try:
                    from PIL import Image

                    with Image.open(raster_path) as im0:
                        w0, h0 = im0.size
                    roi_boost = build_roi_fusion_boost(h0, w0, rois, page_index=0)
                except Exception:
                    roi_boost = None
        semantic_overlay_base64, semantic_saliency_stats = _build_semantic_overlay_base64(
            parsed, raster_path, roi_fusion_boost=roi_boost
        )

        attention = None
        attention_quality = None
        if isinstance(parsed, dict):
            attention = (
                ((parsed.get("image_data") or {}).get("attention_heatmap"))
                or ((parsed.get("features") or {}).get("attention_heatmap"))
            )
            attention_quality = (
                ((parsed.get("image_data") or {}).get("attention_quality"))
                or ((parsed.get("features") or {}).get("attention_quality"))
            )
        attn_level = (
            str((attention_quality or {}).get("level")).lower()
            if isinstance(attention_quality, dict)
            else "low"
        )
        if isinstance(attention, list) and attention:
            vision_overlay = _encode_attention_overlay_base64(attention)
            if vision_overlay and attn_level == "high":
                attention_overlay_base64 = vision_overlay
                source = "vision+rules"
                quality_metrics = {"level": "high", "attention_quality": attention_quality}
            elif vision_overlay and attn_level == "medium" and semantic_overlay_base64:
                attention_overlay_base64 = _blend_overlays_base64(vision_overlay, semantic_overlay_base64, alpha=0.7)
                source = "hybrid-vision-ocr"
                quality_metrics = {"level": "medium", "attention_quality": attention_quality}
            elif semantic_overlay_base64:
                attention_overlay_base64 = semantic_overlay_base64
                source = "ocr-structure-fallback"
                quality_metrics = {"level": "fallback", "attention_quality": attention_quality}
            elif vision_overlay:
                attention_overlay_base64 = vision_overlay
                source = "vision+rules"
                quality_metrics = {"level": "medium", "attention_quality": attention_quality}
        if not attention_overlay_base64 and semantic_overlay_base64:
            attention_overlay_base64 = semantic_overlay_base64
            source = "ocr-structure-fallback"
            quality_metrics = {"level": "fallback", "attention_quality": attention_quality}
        if not attention_overlay_base64:
            attention_overlay_base64 = _build_raster_overlay_base64(raster_path)
            if attention_overlay_base64:
                source = "raster-fallback+rules"
                quality_metrics = {"level": "fallback", "attention_quality": attention_quality}

        # Rule part: include top reasons (без фальш-регионов «тепловой карты» без vision overlay).
        feature_importance: list[dict[str, Any]] = []
        if verdicts:
            per = 1.0 / max(1, len(verdicts))
            for v in verdicts[:10]:
                feature_importance.append({"name": v, "importance": round(per, 4)})
        else:
            feature_importance.append({"name": "NO_RISK_VERDICTS", "importance": 1.0})

        fallback_reason = None
        if not attention_overlay_base64 and not regions and verdicts:
            fallback_reason = "visual_attention_unavailable"
        elif not attention_overlay_base64 and not regions and not verdicts:
            fallback_reason = "no_risk_and_no_visual_attention"

        confidence_explanation = {
            "overall": round(float(auth_score), 4),
            "components": {
                "verdict_signal_strength": round(min(1.0, math.sqrt(len(verdicts)) / 3.0), 4),
                "visual_signal_present": 1.0 if source in ("vision+rules", "hybrid-vision-ocr") else 0.7,
                "metadata_signal_present": 1.0 if evidence.get("metadata") else 0.0,
            },
        }
        payload = {
            "source": source,
            "regions": regions,
            "feature_importance": feature_importance,
            "confidence_explanation": confidence_explanation,
            "quality_metrics": quality_metrics,
        }
        if semantic_saliency_stats:
            payload["saliency_stats"] = semantic_saliency_stats
        if attention_overlay_base64:
            payload["attention_overlay_base64"] = attention_overlay_base64
            payload["heatmap_overlay_version"] = 5
            payload["heatmap_legend_note"] = HEATMAP_LEGEND_NOTE_RU
            odim = _data_url_png_dimensions(attention_overlay_base64)
            if odim:
                payload["overlay_reference_width"] = odim[0]
                payload["overlay_reference_height"] = odim[1]
        if fallback_reason:
            payload["fallback_reason"] = fallback_reason
        return payload


def run_verification_for_document(
    document_id: str,
    storage_root: Path | None = None,
) -> None:
    """Отдельная DB-сессия (фоновые задачи)."""
    from src.db.database import SessionLocal

    root = storage_root or FileStorageService().storage_root
    db = SessionLocal()
    try:
        doc = db.query(Document).filter(Document.document_id == document_id).first()
        if not doc:
            logger.error("Document not found: %s", document_id)
            return
        logger.info(
            "run_verification_for_document document_id=%s status=%s processing_started_at=%s",
            document_id,
            doc.status,
            doc.processing_started_at.isoformat() if doc.processing_started_at else None,
        )
        path = root / doc.file_path
        CheckVerificationPipeline(db, root).run(doc, path)
    finally:
        db.close()
