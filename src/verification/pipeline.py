"""Оркестратор: ingest → parse → visual → metadata → semantic → dedup → fuse."""
from __future__ import annotations

import re
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

from sqlalchemy.orm import Session

from src.models import Document
from src.models.enums import ProcessingStatus
from src.parsers.advanced_parser import AdvancedCheckParser
from src.services.image_processor import ImageProcessor
from src.services.pdf_processor import PDFProcessor
from src.services.file_storage import FileStorageService
from src.verification.perceptual_hash import DEFAULT_PHASH_MAX_HAMMING, phash_hamming_distance
from src.verification.verdict_registry import (
    HIGH_IMPACT_VERDICTS,
    VerdictCode,
    build_verdicts_payload,
    derive_authenticity_from_verdicts,
    normalize_legacy_verdict_message,
)
from src.verification.pdf_page_raster import build_raster_metadata, render_pdf_first_page_png
from src.verification.visual_forensics import collect_visual_verdicts
from src.verification.visual_ml import apply_visual_ml_fusion, merge_visual_ml_evidence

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


class CheckVerificationPipeline:
    def __init__(self, db: Session, storage_root: Path | None = None):
        self.db = db
        self.storage_root = storage_root or FileStorageService().storage_root
        self.parser = AdvancedCheckParser()
        self.pdf_processor = PDFProcessor()
        self.image_processor = ImageProcessor()

    def run(self, document: Document, file_path: Path) -> Document:
        document.status = ProcessingStatus.PROCESSING.value
        self.db.commit()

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

            if parsed.get("error"):
                verdicts.append(VerdictCode.WRONG_BYTES.value)
                evidence["parse"]["parser_error"] = parsed["error"]

            if file_path.is_file() and file_path.suffix.lower() == ".pdf":
                unified_png = render_pdf_first_page_png(file_path)

            # Превью + перцептивный хеш (тот же единый растр, что для ML/яркости)
            self._ensure_thumbnail_and_phash(document, file_path, unified_page_path=unified_png)

            # --- Visual / structure (только если есть parse) ---
            if parsed and not parsed.get("error"):
                rmeta = build_raster_metadata(unified_png)
                v_vis, ev_vis = collect_visual_verdicts(parsed, raster_meta=rmeta)
                ev_vis = merge_visual_ml_evidence(
                    ev_vis, raster_path=unified_png, file_path=file_path
                )
                verdicts.extend(v_vis)
                verdicts = apply_visual_ml_fusion(verdicts, ev_vis)
                evidence["visual"] = ev_vis

            # --- Metadata / security flags ---
            if parsed and not parsed.get("error"):
                v_meta, ev_meta = self._metadata_stage(parsed)
                verdicts.extend(v_meta)
                evidence["metadata"] = ev_meta

            # --- Semantic ---
            if parsed and not parsed.get("error"):
                v_sem, ev_sem = self._semantic_stage(parsed)
                verdicts.extend(v_sem)
                evidence["semantic"] = ev_sem

            # --- Duplicate ---
            v_dup, ev_dup = self._duplicate_stage(document)
            verdicts.extend(v_dup)
            evidence["duplicate"] = ev_dup

            verdicts = self._fuse_verdicts(verdicts)

            self._persist_document(document, parsed, verdicts, evidence, file_path)

        except Exception as e:
            logger.exception("Verification failed for %s", document.document_id)
            document.status = ProcessingStatus.FAILED.value
            document.error_message = str(e)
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
        data = self.parser.extract_all_data(str(file_path))
        evidence["parse"]["source"] = "advanced_parser_pdf"
        return data

    def _metadata_stage(self, parsed: dict[str, Any]) -> tuple[list[str], dict[str, Any]]:
        verdicts: list[str] = []
        ev: dict[str, Any] = {"metadata": parsed.get("metadata"), "flags": []}
        sec = parsed.get("security_data") or {}
        meta = parsed.get("metadata") or {}

        if sec.get("suspicious_metadata") or sec.get("suspicious_producer"):
            producer = (meta.get("producer") or "").strip()
            if not producer:
                verdicts.append(VerdictCode.UNKNOWN_PRODUCER.value)
                ev["flags"].append("empty_producer")
            elif sec.get("suspicious_producer"):
                verdicts.append(VerdictCode.UNKNOWN_PRODUCER.value)
                ev["flags"].append("suspicious_producer")
            else:
                verdicts.append(VerdictCode.FAKE_PROOF_WRONG_METADATA.value)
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
                ev["match_kind"] = "perceptual"
                ev["matched_document_id"] = best_id
                ev["hamming_distance"] = best_dist
                return [VerdictCode.PROOF_EXISTS.value], ev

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

        document.visual_analysis = evidence.get("visual")

        payload = build_verdicts_payload(verdicts, evidence)
        document.extraction_summary = payload

        auth_status, auth_score = derive_authenticity_from_verdicts(verdicts)
        document.authenticity_status = auth_status
        document.authenticity_score = Decimal(str(round(auth_score, 4)))
        document.authenticity_details = {
            "verdicts": verdicts,
            "high_impact": [v for v in verdicts if v in HIGH_IMPACT_VERDICTS],
        }

        document.status = ProcessingStatus.COMPLETED.value
        document.error_message = None
        self.db.commit()
        self.db.refresh(document)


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
        path = root / doc.file_path
        CheckVerificationPipeline(db, root).run(doc, path)
    finally:
        db.close()
