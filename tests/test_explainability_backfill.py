"""Тесты критериев backfill explainability / тепловых карт."""

from __future__ import annotations

from src.models import Document
from src.services.explainability_backfill import document_needs_explainability_refresh


def _doc(explainability_data):
    d = Document()
    d.explainability_data = explainability_data
    return d


def test_refresh_force_overrides_overlay():
    doc = _doc({"attention_overlay_base64": "data:image/png;base64,xxx", "regions": []})
    assert document_needs_explainability_refresh(doc, force=True) is True


def test_skip_when_overlay_present():
    doc = _doc(
        {
            "attention_overlay_base64": "data:image/png;base64,xxx",
            "heatmap_overlay_version": 5,
            "regions": [],
        }
    )
    assert document_needs_explainability_refresh(doc, force=False) is False


def test_overlay_version_4_triggers_refresh():
    doc = _doc(
        {
            "attention_overlay_base64": "data:image/png;base64,xxx",
            "heatmap_overlay_version": 4,
            "regions": [],
        }
    )
    assert document_needs_explainability_refresh(doc, force=False) is True


def test_overlay_version_3_triggers_refresh_for_v4_semantic():
    doc = _doc(
        {
            "attention_overlay_base64": "data:image/png;base64,xxx",
            "heatmap_overlay_version": 3,
            "regions": [],
        }
    )
    assert document_needs_explainability_refresh(doc, force=False) is True


def test_overlay_version_2_triggers_refresh_for_v3_semantic():
    doc = _doc(
        {
            "attention_overlay_base64": "data:image/png;base64,xxx",
            "heatmap_overlay_version": 2,
            "regions": [],
        }
    )
    assert document_needs_explainability_refresh(doc, force=False) is True


def test_overlay_without_version_triggers_refresh():
    doc = _doc({"attention_overlay_base64": "data:image/png;base64,xxx", "regions": []})
    assert document_needs_explainability_refresh(doc, force=False) is True


def test_legacy_regions_without_overlay_need_refresh():
    doc = _doc(
        {
            "regions": [{"x": 0, "y": 0, "width": 50, "height": 10, "intensity": 1, "label": "X"}],
            "source": "rules-only-fallback",
        }
    )
    assert document_needs_explainability_refresh(doc, force=False) is True


def test_new_schema_empty_regions_no_overlay_skip():
    doc = _doc(
        {
            "regions": [],
            "source": "rules-only-fallback",
            "fallback_reason": "visual_attention_unavailable",
            "feature_importance": [{"name": "A", "importance": 0.5}],
        }
    )
    assert document_needs_explainability_refresh(doc, force=False) is False


def test_missing_explainability_need_refresh():
    doc = Document()
    doc.explainability_data = None
    assert document_needs_explainability_refresh(doc, force=False) is True


def test_empty_dict_need_refresh():
    doc = _doc({})
    assert document_needs_explainability_refresh(doc, force=False) is True


def test_whitespace_only_overlay_still_refresh_legacy_regions():
    doc = _doc({"regions": [{"x": 1, "y": 1, "width": 10, "height": 10}], "attention_overlay_base64": "  "})
    assert document_needs_explainability_refresh(doc, force=False) is True


def test_regions_key_missing_need_refresh():
    doc = _doc({"source": "unavailable"})
    assert document_needs_explainability_refresh(doc, force=False) is True
