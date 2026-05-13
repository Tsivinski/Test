"""Регрессии порядка банка / security и allowlist метаданных (аддендум планов)."""

from src.parsers.advanced_parser import AdvancedCheckParser
from src.services import pdf_metadata_allowlist_cache as cache


def test_resolve_bank_key_prefers_issuer_over_text_bank() -> None:
    p = AdvancedCheckParser()
    assert (
        p._resolve_bank_key(
            "x.pdf",
            issuer_bank="Сбербанк",
            text_bank="Т-Банк",
            visual_bank=None,
            visual_confidence=0.0,
            ensemble_bank=None,
            ensemble_confidence=0.0,
        )
        == "Сбербанк"
    )


def test_bank_pdf_metadata_allowlist_ios_channel() -> None:
    p = AdvancedCheckParser()
    rules = [
        {
            "bank_key": "X",
            "channel": "ios",
            "field": "creator",
            "match_kind": "substring",
            "pattern": "Quartz PDFContext",
            "enabled": True,
        }
    ]
    desktop = {"producer": "OpenPDF 1.3.32", "creator": "JasperReports"}
    assert not p._bank_pdf_metadata_allowlist_match("X", desktop, rules)
    ios = {"producer": "iText", "creator": "iOS Version 18.5 Quartz PDFContext"}
    assert p._bank_pdf_metadata_allowlist_match("X", ios, rules)


def test_allowlist_skips_suspicious_producer_for_resolved_bank() -> None:
    p = AdvancedCheckParser()
    rules = [
        {
            "bank_key": "КБ Ренессанс Кредит",
            "channel": "any",
            "field": "producer_or_creator",
            "match_kind": "substring",
            "pattern": "Microsoft",
            "enabled": True,
        }
    ]
    meta = {"producer": "Microsoft® Word 2019", "creator": "Microsoft® Word 2019"}
    text_data = {"analysis": {"bank": "Т-Банк"}, "full_text": "pay"}
    sec = p._analyze_security(
        "/tmp/x.pdf",
        text_data,
        meta,
        bank_key="КБ Ренессанс Кредит",
        pdf_metadata_allowlist=rules,
    )
    assert sec["bank_allowlist_matched"] is True
    assert sec["suspicious_producer"] is False


def test_pipeline_injected_allowlist_via_cache_roundtrip() -> None:
    cache.set_pdf_metadata_allowlist_rules_for_tests(
        [
            {
                "bank_key": "ТестБанк",
                "channel": "any",
                "field": "producer",
                "match_kind": "substring",
                "pattern": "CustomProducer",
                "enabled": True,
            }
        ]
    )
    try:
        rules = cache.get_cached_pdf_metadata_allowlist_rules()
        assert len(rules) == 1
        p = AdvancedCheckParser()
        meta = {"producer": "CustomProducer/1.0", "creator": ""}
        text_data = {"analysis": {"bank": "Другой"}, "full_text": ""}
        sec = p._analyze_security(
            "/tmp/y.pdf",
            text_data,
            meta,
            bank_key="ТестБанк",
            pdf_metadata_allowlist=rules,
        )
        assert sec["bank_allowlist_matched"] is True
    finally:
        cache.set_pdf_metadata_allowlist_rules_for_tests([])


def test_trusted_producer_still_flags_other_bank_in_producer_map() -> None:
    """Глобально «доверенный» producer (Tinkoff) не должен скрывать несоответствие банка Сбер."""
    p = AdvancedCheckParser()
    meta = {"producer": "Tinkoff Mobile", "creator": ""}
    text_data = {"analysis": {"bank": "Сбербанк"}, "full_text": "чек"}
    sec = p._analyze_security(
        "/tmp/z.pdf",
        text_data,
        meta,
        bank_key="Сбербанк",
        pdf_metadata_allowlist=[],
    )
    assert sec["suspicious_producer"] is True
    assert any("Т-Банк" in str(x) or "тинькофф" in str(x).lower() for x in sec["red_flags"])
