from __future__ import annotations

import argparse
import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parent.parent
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

from src.db.database import SessionLocal
from src.models import Document
from src.services.file_storage import FileStorageService
from src.services.explainability_backfill import document_needs_explainability_refresh
from src.verification.pipeline import CheckVerificationPipeline


def main() -> int:
    parser = argparse.ArgumentParser(
        description=(
            "Пересчёт explainability_data и тепловых карт для уже сохранённых документов. "
            "По умолчанию перепроцессирует все документы, у которых на диске есть файл. "
            "Флаг --incremental ограничивает прогон только «устаревшими» записями "
            "(без PNG overlay / со старыми regions)."
        )
    )
    parser.add_argument("--batch-size", type=int, default=50)
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument(
        "--incremental",
        action="store_true",
        help="Только документы, которым нужно обновление XAI (не трогать уже актуальные)",
    )
    args = parser.parse_args()

    storage_root = FileStorageService().storage_root
    db = SessionLocal()
    processed = 0
    success = 0
    failed = 0
    skipped = 0

    try:
        q = db.query(Document).order_by(Document.created_at.asc(), Document.id.asc())
        if args.limit > 0:
            q = q.limit(args.limit)
        docs = q.all()
        total = len(docs)
        mode = "incremental" if args.incremental else "full"
        print(f"Backfill start: total={total}, mode={mode}, batch_size={args.batch_size}")

        for i, doc in enumerate(docs, start=1):
            if args.incremental and not document_needs_explainability_refresh(doc, force=False):
                skipped += 1
                continue
            file_path = storage_root / str(doc.file_path)
            if not file_path.exists():
                failed += 1
                print(f"[{i}/{total}] missing file: {doc.document_id} ({file_path})")
                continue

            try:
                CheckVerificationPipeline(db, storage_root).run(doc, file_path)
                success += 1
                processed += 1
                if processed % max(1, args.batch_size) == 0:
                    print(f"Progress: processed={processed}, success={success}, failed={failed}, skipped={skipped}")
            except Exception as exc:
                failed += 1
                print(f"[{i}/{total}] failed {doc.document_id}: {exc}")
                db.rollback()
                continue
    finally:
        db.close()

    print(
        "Backfill done: "
        f"success={success}, failed={failed}, skipped={skipped}, processed={processed}"
    )
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
