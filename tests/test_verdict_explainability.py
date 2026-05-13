"""Тесты персонализированных explain_bullets / explain_summary в extraction_summary."""

from __future__ import annotations

from src.verification.verdict_registry import VerdictCode, build_verdicts_payload


def test_build_verdicts_payload_human_bullets_and_debug_for_modified() -> None:
    evidence = {
        "visual": {
            "visual_notes": {
                "suspicious_content": True,
                "max_distinct_fonts": 14,
                "thresholds": {"font_count": 8, "layout_complexity": 12.0},
                "max_layout_complexity": 3.0,
            },
        },
    }
    parsed: dict = {}
    verdicts = [VerdictCode.FAKE_PROOF_MODIFIED.value, VerdictCode.FAKE_PROOF_FONTS_NOT_MATCH.value]
    payload = build_verdicts_payload(verdicts, evidence, parsed=parsed)
    detail = {d["code"]: d for d in payload["verdicts_detail"]}
    mod = detail[VerdictCode.FAKE_PROOF_MODIFIED.value]
    assert mod.get("explain_summary_ru")
    assert "explain_bullets" in mod
    assert not any("suspicious_content=true" in b for b in mod["explain_bullets"])
    assert "explain_debug" in mod
    assert any("suspicious_content" in b for b in mod["explain_debug"])
    fonts = detail[VerdictCode.FAKE_PROOF_FONTS_NOT_MATCH.value]
    assert any("шрифт" in b.lower() for b in fonts.get("explain_bullets", []))
    assert fonts.get("explain_summary_ru")


def test_fake_proof_parent_human_and_debug() -> None:
    evidence = {"visual": {"ml_layer": {"enabled": True, "fake_risk": 0.42, "backend": "onnx"}}}
    verdicts = [
        VerdictCode.FAKE_PROOF.value,
        VerdictCode.FAKE_PROOF_MODIFIED.value,
    ]
    payload = build_verdicts_payload(verdicts, evidence, parsed={})
    fp = next(d for d in payload["verdicts_detail"] if d["code"] == VerdictCode.FAKE_PROOF.value)
    assert "explain_bullets" in fp
    assert any("правок" in b.lower() for b in fp["explain_bullets"])
    assert any("42" in b or "риск" in b.lower() for b in fp["explain_bullets"])
    assert fp.get("explain_debug")
    assert any("fake_risk" in b for b in fp["explain_debug"])
