"""Тесты визуального слоя: эвристики, fusion ML, метаданные единого растра."""
from __future__ import annotations

from src.verification.verdict_registry import VerdictCode
from src.verification.visual_forensics import collect_visual_verdicts
from src.verification.visual_ml import VISUAL_HEURISTIC_SUBTYPES, apply_visual_ml_fusion, merge_visual_ml_evidence


def test_collect_visual_includes_thresholds_in_notes():
    parsed = {
        "security_data": {},
        "structure_data": {"pages": []},
        "image_data": {},
    }
    _, ev = collect_visual_verdicts(parsed)
    assert "thresholds" in ev["visual_notes"]
    assert "font_count" in ev["visual_notes"]["thresholds"]


def test_collect_visual_raster_meta_overrides_brightness():
    parsed = {
        "security_data": {},
        "structure_data": {"pages": []},
        "image_data": {"visual_features": {"mean_brightness": 0.5}},
    }
    rmeta = {"mean_brightness": 0.04, "width": 100, "height": 200, "source": "unified_raster"}
    _, ev = collect_visual_verdicts(parsed, raster_meta=rmeta)
    assert ev["visual_notes"]["mean_brightness_source"] == "unified_raster"
    assert ev["visual_notes"]["mean_brightness"] == 0.04
    assert "unified_raster" in ev
    assert ev["unified_raster"]["width"] == 100


def test_apply_visual_ml_fusion_aligns_with_heuristic():
    ev = {
        "ml_layer": {
            "enabled": True,
            "fake_risk": 0.8,
        }
    }
    verdicts = [VerdictCode.FAKE_PROOF_FONTS_NOT_MATCH.value]
    out = apply_visual_ml_fusion(verdicts, ev)
    assert VerdictCode.FAKE_PROOF.value in out
    assert ev["ml_layer"]["elevated_risk"] is False


def test_apply_visual_ml_fusion_standalone_elevated_only():
    ev = {
        "ml_layer": {
            "enabled": True,
            "fake_risk": 0.95,
        }
    }
    verdicts: list[str] = []
    out = apply_visual_ml_fusion(verdicts, ev)
    assert VerdictCode.FAKE_PROOF.value not in out
    assert ev["ml_layer"]["elevated_risk"] is True


def test_apply_visual_ml_fusion_skips_on_error():
    ev = {"ml_layer": {"enabled": True, "error": "x", "fake_risk": 0.99}}
    verdicts = [VerdictCode.FAKE_PROOF_FONTS_NOT_MATCH.value]
    out = apply_visual_ml_fusion(verdicts, ev)
    assert VerdictCode.FAKE_PROOF.value not in out


def test_visual_heuristic_subtypes_set():
    assert VerdictCode.FAKE_PROOF_MODIFIED.value in VISUAL_HEURISTIC_SUBTYPES


def test_merge_visual_ml_stub_without_env(monkeypatch):
    monkeypatch.delenv("VISUAL_ML_MODEL_PATH", raising=False)
    merged = merge_visual_ml_evidence({}, raster_path=None, file_path=None)
    assert merged["ml_layer"]["enabled"] is False
    assert "note" in merged["ml_layer"]
