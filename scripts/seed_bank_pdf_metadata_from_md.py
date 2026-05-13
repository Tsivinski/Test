#!/usr/bin/env python3
"""Импорт правил allowlist из docs/bank_check_pdf_metadata.md (GFM-таблица)."""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

# корень репозитория
ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from sqlalchemy.orm import Session  # noqa: E402

from src.db.database import SessionLocal, engine  # noqa: E402
from src.db.database import Base  # noqa: E402
import src.models  # noqa: F401, E402
from src.models.bank_pdf_metadata_allowlist import BankPdfMetadataAllowlist  # noqa: E402
from src.services.pdf_metadata_allowlist_cache import refresh_pdf_metadata_allowlist_from_db  # noqa: E402


def _split_row(line: str) -> list[str]:
    line = line.strip()
    if not line.startswith("|"):
        return []
    parts = [p.strip() for p in line.strip("|").split("|")]
    return parts


def _is_sep_row(cells: list[str]) -> bool:
    if not cells:
        return False
    return all(re.fullmatch(r":?-{3,}:?", c or "") for c in cells)


def _cell_text(s: str) -> str | None:
    t = (s or "").strip()
    if not t or t in ("-", "—", "–"):
        return None
    if "не существует" in t.lower() or "чека pdf" in t.lower():
        return None
    return t


def parse_md(path: Path) -> list[dict]:
    lines = path.read_text(encoding="utf-8").splitlines()
    rows: list[list[str]] = []
    for line in lines:
        cells = _split_row(line)
        if len(cells) < 5:
            continue
        if _is_sep_row(cells):
            continue
        rows.append(cells)
    if not rows:
        return []
    header = rows[0]
    if len(header) < 5:
        return []
    out: list[dict] = []
    for cells in rows[1:]:
        while len(cells) < 5:
            cells.append("")
        bank = _cell_text(cells[0])
        if not bank:
            continue
        creator = _cell_text(cells[1])
        producer = _cell_text(cells[2])
        ios_ctx = _cell_text(cells[3])
        ios_creator = _cell_text(cells[4])

        def add_rule(
            channel: str, field: str, pattern: str, priority: int
        ) -> None:
            pat = pattern.strip()
            if len(pat) < 2:
                return
            out.append(
                {
                    "bank_key": bank[:200],
                    "channel": channel,
                    "field": field,
                    "match_kind": "substring",
                    "pattern": pat[:2000],
                    "priority": priority,
                    "enabled": True,
                    "comment": f"seed from {path.name}",
                }
            )

        if producer:
            add_rule("any", "producer", producer, 10)
        if creator:
            add_rule("any", "creator", creator, 10)
        if ios_ctx:
            add_rule("ios", "producer_or_creator", ios_ctx, 20)
        if ios_creator:
            add_rule("ios", "creator", ios_creator, 20)
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument(
        "--md",
        type=Path,
        default=ROOT / "docs" / "bank_check_pdf_metadata.md",
    )
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()
    rules = parse_md(args.md)
    print(f"Parsed {len(rules)} rule candidates from {args.md}")
    if args.dry_run:
        for r in rules[:15]:
            print(r)
        print("...")
        return
    Base.metadata.create_all(bind=engine)
    db: Session = SessionLocal()
    try:
        n = 0
        for spec in rules:
            exists = (
                db.query(BankPdfMetadataAllowlist)
                .filter(
                    BankPdfMetadataAllowlist.bank_key == spec["bank_key"],
                    BankPdfMetadataAllowlist.channel == spec["channel"],
                    BankPdfMetadataAllowlist.field == spec["field"],
                    BankPdfMetadataAllowlist.pattern == spec["pattern"],
                )
                .first()
            )
            if exists:
                continue
            db.add(BankPdfMetadataAllowlist(**spec))
            n += 1
        db.commit()
        print(f"Inserted {n} new rules")
        refresh_pdf_metadata_allowlist_from_db(db)
    finally:
        db.close()


if __name__ == "__main__":
    main()
