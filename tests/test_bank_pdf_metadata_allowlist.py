"""Allowlist ORM + кэш, поле both, сравнение эталона (smoke)."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pytest
from PIL import Image
from sqlalchemy.orm import Session

from src.db.database import Base, engine
from src.db.database import SessionLocal
from src.models.bank_pdf_metadata_allowlist import BankPdfMetadataAllowlist
from src.parsers.advanced_parser import AdvancedCheckParser
from src.services import pdf_metadata_allowlist_cache as cache
from src.services.pdf_metadata_allowlist_cache import refresh_pdf_metadata_allowlist_from_db
from src.verification.reference_template_matching import _compare_pages


@pytest.fixture()
def db_session() -> Session:
    Base.metadata.create_all(bind=engine)
    s = SessionLocal()
    try:
        yield s
    finally:
        s.query(BankPdfMetadataAllowlist).delete()
        s.commit()
        s.close()


def test_pdf_metadata_rule_both_requires_each_field() -> None:
    p = AdvancedCheckParser()
    assert not p._pdf_metadata_rule_matches_field(
        "both", "substring", "Hello", producer="Hello", creator="World"
    )
    assert p._pdf_metadata_rule_matches_field(
        "both", "substring", "Hi", producer="Hi there", creator="x Hi y"
    )


def test_empty_producer_not_flagged_when_allowlist_matched() -> None:
    p = AdvancedCheckParser()
    rules = [
        {
            "bank_key": "DemoBank",
            "channel": "any",
            "field": "creator",
            "match_kind": "substring",
            "pattern": "Quartz",
            "enabled": True,
        }
    ]
    meta = {"producer": "", "creator": "Quartz PDFContext"}
    sec = p._analyze_security(
        "/tmp/x.pdf",
        {"analysis": {"bank": "X"}, "full_text": ""},
        meta,
        bank_key="DemoBank",
        pdf_metadata_allowlist=rules,
    )
    assert sec["bank_allowlist_matched"] is True
    assert not any("Отсутствует информация о producer" in str(x) for x in sec["red_flags"])


def test_refresh_cache_from_db(db_session: Session) -> None:
    cache.set_pdf_metadata_allowlist_rules_for_tests([])
    db_session.add(
        BankPdfMetadataAllowlist(
            bank_key="CacheBank",
            channel="any",
            field="producer",
            match_kind="substring",
            pattern="SeedProd",
            priority=5,
            enabled=True,
        )
    )
    db_session.commit()
    refresh_pdf_metadata_allowlist_from_db(db_session)
    rules = cache.get_cached_pdf_metadata_allowlist_rules()
    assert any(r.get("bank_key") == "CacheBank" for r in rules)
    cache.set_pdf_metadata_allowlist_rules_for_tests([])


def test_compare_pages_identical_png(tmp_path: Path) -> None:
    a = tmp_path / "a.png"
    b = tmp_path / "b.png"
    arr = (np.random.rand(120, 90) * 255).astype(np.uint8)
    Image.fromarray(arr, mode="L").save(a)
    Image.fromarray(arr.copy(), mode="L").save(b)
    m = _compare_pages(a, b, phash_max_norm=16, w_phash=0.5, w_ssim=0.5)
    assert m["combined_score"] is not None
    assert float(m["combined_score"]) >= 0.85
