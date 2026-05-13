"""Тесты единой проверки чека и реестра вердиктов."""
from __future__ import annotations

from decimal import Decimal
from pathlib import Path

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from src.db.database import Base
from src.models import Document, User, Company
from src.models.enums import AuthenticityStatus, ProcessingStatus
from src.verification.verdict_registry import (
    VerdictCode,
    derive_authenticity_from_verdicts,
    normalize_legacy_verdict_message,
    verdict_message_ru,
)
from src.verification.pipeline import CheckVerificationPipeline


def test_empty_verdicts_authentic():
    st, sc = derive_authenticity_from_verdicts([])
    assert st == AuthenticityStatus.AUTHENTIC.value
    assert sc >= 0.9


def test_fake_proof_is_fake():
    st, _ = derive_authenticity_from_verdicts([VerdictCode.FAKE_PROOF.value])
    assert st == AuthenticityStatus.FAKE.value


def test_any_other_verdict_suspicious():
    st, _ = derive_authenticity_from_verdicts([VerdictCode.UNKNOWN_PRODUCER.value])
    assert st == AuthenticityStatus.SUSPICIOUS.value


def test_wrong_bytes_is_suspicious_not_fake():
    st, _ = derive_authenticity_from_verdicts([VerdictCode.WRONG_BYTES.value])
    assert st == AuthenticityStatus.SUSPICIOUS.value


def test_wrong_bytes_with_fake_proof_still_fake():
    st, _ = derive_authenticity_from_verdicts(
        [VerdictCode.WRONG_BYTES.value, VerdictCode.FAKE_PROOF.value]
    )
    assert st == AuthenticityStatus.FAKE.value


def test_normalize_legacy_invalid_structure():
    assert (
        normalize_legacy_verdict_message("INVALID_PDF_STRUCTURE in report")
        == VerdictCode.WRONG_BYTES.value
    )


def test_normalize_legacy_russian_date_metadata():
    assert (
        normalize_legacy_verdict_message("Дата модификации раньше даты создания")
        == VerdictCode.FAKE_PROOF_WRONG_METADATA.value
    )


def test_metadata_stage_both_suspicious_flags_add_both_verdicts():
    """Не теряем FAKE_PROOF_WRONG_METADATA при одновременном suspicious_producer."""
    pipe = CheckVerificationPipeline.__new__(CheckVerificationPipeline)  # type: ignore[misc]
    parsed = {
        "metadata": {"producer": "EvilProducer", "creator": ""},
        "security_data": {
            "suspicious_metadata": True,
            "suspicious_producer": True,
            "red_flags": [],
        },
    }
    v, ev = pipe._metadata_stage(parsed)
    assert VerdictCode.UNKNOWN_PRODUCER.value in v
    assert VerdictCode.FAKE_PROOF_WRONG_METADATA.value in v
    assert "suspicious_producer" in ev["flags"]
    assert "metadata_tamper" in ev["flags"]


def test_verdict_message_ru():
    assert "дубликат" in verdict_message_ru(VerdictCode.PROOF_EXISTS.value).lower() or "уже" in verdict_message_ru(
        VerdictCode.PROOF_EXISTS.value
    )


@pytest.fixture
def memory_db():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)
    db = Session()
    try:
        co = Company(name="CoDup", is_active=True)
        db.add(co)
        db.commit()
        db.refresh(co)
        u = User(
            email="u1@example.com",
            password_hash="x",
            company_id=co.id,
            role="user",
            is_active=True,
        )
        db.add(u)
        db.commit()
        db.refresh(u)
        yield db, co.id, u.id
    finally:
        db.close()


def test_duplicate_proof_exists(memory_db):
    db, cid, uid = memory_db
    h = "a" * 64
    d1 = Document(
        document_id="doc_first",
        user_id=uid,
        company_id=cid,
        filename="a.pdf",
        original_filename="a.pdf",
        file_path="documents/x/a.pdf",
        file_size=10,
        file_hash=h,
        status=ProcessingStatus.COMPLETED.value,
        authenticity_status=AuthenticityStatus.AUTHENTIC.value,
        authenticity_score=Decimal("0.95"),
    )
    d2 = Document(
        document_id="doc_second",
        user_id=uid,
        company_id=cid,
        filename="a.pdf",
        original_filename="a.pdf",
        file_path="documents/x/b.pdf",
        file_size=10,
        file_hash=h,
        status=ProcessingStatus.PENDING.value,
    )
    db.add(d1)
    db.add(d2)
    db.commit()

    pipe = CheckVerificationPipeline(db)
    v_dup, ev_dup = pipe._duplicate_stage(d2)
    assert VerdictCode.PROOF_EXISTS.value in v_dup
    assert ev_dup.get("match_kind") == "exact"


def test_duplicate_perceptual_phash(memory_db):
    db, cid, uid = memory_db
    ph = "dh1:0123456789abcdef"
    d1 = Document(
        document_id="doc_a",
        user_id=uid,
        company_id=cid,
        filename="a.pdf",
        original_filename="a.pdf",
        file_path="documents/x/a.pdf",
        file_size=10,
        file_hash="a" * 64,
        content_phash=ph,
        status=ProcessingStatus.COMPLETED.value,
        authenticity_status=AuthenticityStatus.AUTHENTIC.value,
        authenticity_score=Decimal("0.95"),
    )
    d2 = Document(
        document_id="doc_b",
        user_id=uid,
        company_id=cid,
        filename="b.pdf",
        original_filename="b.pdf",
        file_path="documents/x/b.pdf",
        file_size=11,
        file_hash="b" * 64,
        content_phash=ph,
        status=ProcessingStatus.PENDING.value,
    )
    db.add(d1)
    db.add(d2)
    db.commit()

    pipe = CheckVerificationPipeline(db)
    v_dup, ev_dup = pipe._duplicate_stage(d2)
    assert v_dup == []
    assert ev_dup.get("perceptual_match_kind") == "perceptual"
    assert ev_dup.get("perceptual_hamming_distance") == 0


def test_pipeline_run_records_processing_timing(memory_db, tmp_path):
    db, cid, uid = memory_db
    root = tmp_path / "uploads"
    root.mkdir(parents=True)
    rel = Path("documents") / str(cid) / str(uid) / "timing" / "f.pdf"
    full = root / rel
    full.parent.mkdir(parents=True, exist_ok=True)
    pdf_bytes = b"%PDF-1.4 pytest"
    full.write_bytes(pdf_bytes)

    doc = Document(
        document_id="doc_timing",
        user_id=uid,
        company_id=cid,
        filename="f.pdf",
        original_filename="f.pdf",
        file_path=rel.as_posix(),
        file_size=len(pdf_bytes),
        status=ProcessingStatus.PENDING.value,
    )
    db.add(doc)
    db.commit()
    db.refresh(doc)

    pipe = CheckVerificationPipeline(db, root)
    pipe.run(doc, full)
    db.refresh(doc)

    assert doc.processing_started_at is not None
    assert doc.processing_completed_at is not None
    assert doc.processing_time_ms is not None
    assert doc.processing_time_ms > 0
    assert doc.status == ProcessingStatus.COMPLETED.value


def test_phash_hamming_distance():
    from src.verification.perceptual_hash import phash_hamming_distance

    assert phash_hamming_distance("dh1:0000000000000000", "dh1:0000000000000000") == 0
    assert phash_hamming_distance("dh1:0000000000000000", "dh1:0000000000000001") == 1


def test_visual_ml_stub_layer():
    from src.verification.visual_ml import merge_visual_ml_evidence

    merged = merge_visual_ml_evidence({"visual_notes": {}}, file_path=None)
    assert "ml_layer" in merged
    assert "enabled" in merged["ml_layer"]
