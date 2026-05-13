#!/usr/bin/env python3
from __future__ import annotations

import argparse
import json
import shutil
import sys
import uuid
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pikepdf
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

_REPO_ROOT = Path(__file__).resolve().parents[1]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

import src.models  # noqa: F401
from src.db.database import Base, SessionLocal
from src.models import Company, Document, User
from src.models.enums import ProcessingStatus
from src.verification.pipeline import CheckVerificationPipeline
from src.verification.verdict_registry import VerdictCode


@dataclass
class GeneratedItem:
    path: Path
    target_verdict: str
    mutation_type: str
    source_pdf: Path
    skipped: bool = False
    skip_reason: str = ""


def detect_missing_verdicts() -> tuple[list[str], list[str]]:
    canonical = [v.value for v in VerdictCode]
    observed: set[str] = set()
    db = SessionLocal()
    try:
        docs = db.query(Document).all()
        for d in docs:
            for src in (d.extraction_summary, d.authenticity_details):
                if not isinstance(src, dict):
                    continue
                verdicts = src.get("verdicts")
                if isinstance(verdicts, list):
                    for v in verdicts:
                        if isinstance(v, str) and v.strip():
                            observed.add(v.strip())
    finally:
        db.close()
    missing = [v for v in canonical if v not in observed]
    return canonical, missing


def mutate_metadata(input_pdf: Path, output_pdf: Path, producer: str) -> None:
    with pikepdf.open(input_pdf) as pdf:
        meta = pdf.docinfo
        meta["/Producer"] = producer
        pdf.save(output_pdf)


def mutate_overlay_text(input_pdf: Path, output_pdf: Path, text: str) -> None:
    import fitz

    doc = fitz.open(str(input_pdf))
    if len(doc) == 0:
        raise RuntimeError("PDF has no pages")
    page = doc[0]
    page.insert_text((36, 36), text, fontsize=11)
    doc.save(str(output_pdf))
    doc.close()


def mutate_blank_like(output_pdf: Path) -> None:
    import fitz

    doc = fitz.open()
    page = doc.new_page(width=595, height=842)
    page.insert_text((72, 72), "test", fontsize=10)
    doc.save(str(output_pdf))
    doc.close()


def generate_for_verdict(
    target_verdict: str, sources: list[Path], out_dir: Path, per_verdict: int
) -> list[GeneratedItem]:
    out_dir.mkdir(parents=True, exist_ok=True)
    items: list[GeneratedItem] = []

    def next_out(i: int) -> Path:
        return out_dir / f"{target_verdict.lower()}_{i+1}_{uuid.uuid4().hex[:8]}.pdf"

    # Some verdicts are not practical to generate from modified PDFs.
    impractical = {VerdictCode.UNKNOWN_FILE.value}
    if target_verdict in impractical:
        return [
            GeneratedItem(
                path=out_dir / f"{target_verdict.lower()}_skipped.pdf",
                target_verdict=target_verdict,
                mutation_type="skipped",
                source_pdf=sources[0] if sources else Path(),
                skipped=True,
                skip_reason="not feasible for PDF-only generation",
            )
        ]

    for i in range(per_verdict):
        src = sources[i % len(sources)]
        out = next_out(i)
        try:
            if target_verdict == VerdictCode.UNKNOWN_PRODUCER.value:
                mutate_metadata(src, out, producer="Canva Fake PDF")
                mtype = "metadata_producer_suspicious"
            elif target_verdict == VerdictCode.DATE_NOT_MATCH.value:
                mutate_overlay_text(src, out, "Дата операции: 31.12.2099 23:59")
                mtype = "overlay_future_date"
            elif target_verdict == VerdictCode.WRONG_STATUS.value:
                mutate_overlay_text(src, out, "Статус операции: Отклонен")
                mtype = "overlay_failed_status"
            elif target_verdict in (
                VerdictCode.FAKE_PROOF_MODIFIED.value,
                VerdictCode.FAKE_PROOF.value,
            ):
                mutate_overlay_text(src, out, "MODIFIED DOCUMENT TEST OVERLAY")
                mtype = "overlay_modified_content"
            elif target_verdict == VerdictCode.INCORRECT.value:
                mutate_blank_like(out)
                mtype = "blank_like_pdf"
            else:
                # Generic fallback mutation.
                mutate_overlay_text(src, out, f"TARGET:{target_verdict}")
                mtype = "overlay_generic"
            items.append(
                GeneratedItem(
                    path=out, target_verdict=target_verdict, mutation_type=mtype, source_pdf=src
                )
            )
        except Exception as e:
            items.append(
                GeneratedItem(
                    path=out,
                    target_verdict=target_verdict,
                    mutation_type="failed",
                    source_pdf=src,
                    skipped=True,
                    skip_reason=str(e),
                )
            )
    return items


def verify_generated(items: list[GeneratedItem], db_path: Path, storage_root: Path) -> list[dict[str, Any]]:
    engine = create_engine(f"sqlite:///{db_path}")
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine)
    db = Session()
    storage_root.mkdir(parents=True, exist_ok=True)
    pipe = CheckVerificationPipeline(db, storage_root=storage_root)
    results: list[dict[str, Any]] = []
    try:
        for item in items:
            if item.skipped or not item.path.exists():
                results.append(
                    {
                        "generated_pdf_path": str(item.path),
                        "target_verdict": item.target_verdict,
                        "mutation_type": item.mutation_type,
                        "target_hit": False,
                        "skipped": True,
                        "skip_reason": item.skip_reason,
                        "observed_verdicts": [],
                    }
                )
                continue
            co = Company(name=f"GapsetCo_{uuid.uuid4().hex[:6]}", is_active=True)
            db.add(co)
            db.commit()
            db.refresh(co)
            user = User(
                email=f"gapset_{uuid.uuid4().hex[:10]}@local.invalid",
                password_hash="!",
                company_id=co.id,
                role="user",
                is_active=True,
            )
            db.add(user)
            db.commit()
            db.refresh(user)
            doc = Document(
                document_id=f"gap_{uuid.uuid4().hex[:24]}",
                user_id=user.id,
                company_id=co.id,
                filename=item.path.name,
                original_filename=item.path.name,
                file_path=str(item.path),
                file_size=item.path.stat().st_size,
                file_hash="",
                status=ProcessingStatus.PENDING.value,
            )
            db.add(doc)
            db.commit()
            db.refresh(doc)
            pipe.run(doc, item.path)
            db.refresh(doc)
            verdicts = []
            if isinstance(doc.extraction_summary, dict):
                vv = doc.extraction_summary.get("verdicts")
                if isinstance(vv, list):
                    verdicts = [str(v) for v in vv if str(v).strip()]
            target_hit = item.target_verdict in verdicts
            results.append(
                {
                    "generated_pdf_path": str(item.path),
                    "target_verdict": item.target_verdict,
                    "mutation_type": item.mutation_type,
                    "target_hit": target_hit,
                    "skipped": False,
                    "skip_reason": "",
                    "authenticity_status": doc.authenticity_status,
                    "observed_verdicts": verdicts,
                }
            )
    finally:
        db.close()
    return results


def main() -> int:
    parser = argparse.ArgumentParser(description="Detect missing verdicts and generate gapset PDFs")
    parser.add_argument("--source-dir", default="", help="Directory with source original PDFs")
    parser.add_argument("--per-verdict", type=int, default=3, help="How many files per missing verdict")
    parser.add_argument(
        "--artifacts-dir",
        default="artifacts/verdict_gapset",
        help="Root output directory for generated gapset",
    )
    parser.add_argument("--detect-only", action="store_true", help="Only print missing verdicts")
    parser.add_argument("--verify", action="store_true", help="Run verification for generated PDFs")
    args = parser.parse_args()

    per_verdict = max(1, min(5, args.per_verdict))
    artifacts_dir = Path(args.artifacts_dir).resolve()
    generated_root = artifacts_dir / "generated"
    manifest_path = artifacts_dir / "verdict_gap_manifest.jsonl"
    accepted_path = artifacts_dir / "accepted_manifest.jsonl"

    canonical, missing = detect_missing_verdicts()
    print("Canonical verdicts:", canonical)
    print("Missing verdicts:", missing)
    if args.detect_only:
        return 0

    source_dir = Path(args.source_dir).resolve() if args.source_dir else None
    if not source_dir or not source_dir.is_dir():
        print("--source-dir is required for generation and must exist", file=sys.stderr)
        return 2
    sources = sorted(source_dir.glob("*.pdf"))
    if not sources:
        print("No PDF files found in --source-dir", file=sys.stderr)
        return 2

    artifacts_dir.mkdir(parents=True, exist_ok=True)
    generated_items: list[GeneratedItem] = []
    for verdict in missing:
        target_dir = generated_root / verdict
        generated_items.extend(generate_for_verdict(verdict, sources, target_dir, per_verdict))

    with manifest_path.open("w", encoding="utf-8") as fw:
        for item in generated_items:
            fw.write(
                json.dumps(
                    {
                        "source_pdf_path": str(item.source_pdf),
                        "generated_pdf_path": str(item.path),
                        "target_verdict": item.target_verdict,
                        "mutation_type": item.mutation_type,
                        "skipped": item.skipped,
                        "skip_reason": item.skip_reason,
                    },
                    ensure_ascii=False,
                )
                + "\n"
            )
    print("Generated manifest:", manifest_path)

    if not args.verify:
        return 0

    verify_db = artifacts_dir / "gapset_verify.sqlite"
    verify_storage = artifacts_dir / "gapset_verify_storage"
    if verify_db.exists():
        verify_db.unlink()
    results = verify_generated(generated_items, verify_db, verify_storage)
    with accepted_path.open("w", encoding="utf-8") as fw:
        for row in results:
            if row.get("target_hit"):
                fw.write(json.dumps(row, ensure_ascii=False) + "\n")
    print("Accepted manifest:", accepted_path)
    by_target: dict[str, dict[str, int]] = {}
    for row in results:
        t = str(row.get("target_verdict") or "")
        by_target.setdefault(t, {"generated": 0, "hits": 0, "skipped": 0})
        by_target[t]["generated"] += 1
        if row.get("target_hit"):
            by_target[t]["hits"] += 1
        if row.get("skipped"):
            by_target[t]["skipped"] += 1
    print("Summary by target:", json.dumps(by_target, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
