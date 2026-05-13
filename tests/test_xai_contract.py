from __future__ import annotations

import base64
from io import BytesIO
from pathlib import Path

import numpy as np
from PIL import Image

from src.api.v1.ml.explain import _normalize_explainability
from src.verification.pipeline import CheckVerificationPipeline


class _DocStub:
    def __init__(self, explainability_data=None, visual_analysis=None, extraction_summary=None):
        self.document_id = "doc_stub"
        self.explainability_data = explainability_data
        self.visual_analysis = visual_analysis
        self.extraction_summary = extraction_summary
        self.updated_at = None


def test_normalize_explainability_contract() -> None:
    doc = _DocStub(
        explainability_data={
            "regions": [{"x": 5, "y": 10, "width": 15, "height": 12, "intensity": 0.7}],
            "feature_importance": [{"name": "WRONG_STATUS", "importance": 0.5}],
            "confidence_explanation": {"overall": 0.42},
            "source": "vision+rules",
            "attention_overlay_base64": "data:image/png;base64,AAAA",
            "fallback_reason": "visual_attention_unavailable",
        },
        visual_analysis={"has": "data"},
        extraction_summary={"verdicts": ["WRONG_STATUS"]},
    )
    out = _normalize_explainability(doc)
    assert isinstance(out["regions"], list)
    assert isinstance(out["feature_importance"], list)
    assert isinstance(out["confidence_explanation"], dict)
    assert out["source"] == "vision+rules"
    assert out["verdicts_count"] == 1
    assert out["attention_overlay_base64"] == "data:image/png;base64,AAAA"
    assert out["fallback_reason"] == "visual_attention_unavailable"
    assert isinstance(out["quality_metrics"], dict)
    assert out.get("heatmap_overlay_version") is None
    assert out.get("saliency_stats") is None
    assert out.get("heatmap_legend_note") is None


def test_normalize_explainability_passes_overlay_reference_dimensions() -> None:
    doc = _DocStub(
        explainability_data={
            "regions": [],
            "feature_importance": [],
            "confidence_explanation": {},
            "source": "ocr-structure-fallback",
            "attention_overlay_base64": "data:image/png;base64,QQ==",
            "heatmap_overlay_version": 5,
            "overlay_reference_width": 640,
            "overlay_reference_height": 480,
        },
    )
    out = _normalize_explainability(doc)
    assert out["overlay_reference_width"] == 640
    assert out["overlay_reference_height"] == 480
def test_normalize_explainability_passes_saliency_stats_and_legend() -> None:
    doc = _DocStub(
        explainability_data={
            "regions": [],
            "feature_importance": [],
            "confidence_explanation": {},
            "source": "ocr-structure-fallback",
            "attention_overlay_base64": "data:image/png;base64,QQ==",
            "heatmap_overlay_version": 5,
            "saliency_stats": {"stamp_layer": True, "p95": 0.5},
            "heatmap_legend_note": "Относительная шкала.",
        },
    )
    out = _normalize_explainability(doc)
    assert out["heatmap_overlay_version"] == 5
    assert out["saliency_stats"] == {"stamp_layer": True, "p95": 0.5}
    assert out["heatmap_legend_note"] == "Относительная шкала."


def test_normalize_explainability_passes_overlay_version() -> None:
    doc = _DocStub(
        explainability_data={
            "regions": [],
            "feature_importance": [],
            "confidence_explanation": {},
            "source": "ocr-structure-fallback",
            "attention_overlay_base64": "data:image/png;base64,QQ==",
            "heatmap_overlay_version": 5,
        },
    )
    out = _normalize_explainability(doc)
    assert out["heatmap_overlay_version"] == 5


def test_normalize_explainability_overlay_version_string_coercion() -> None:
    doc = _DocStub(
        explainability_data={
            "regions": [],
            "feature_importance": [],
            "confidence_explanation": {},
            "source": "ocr-structure-fallback",
            "attention_overlay_base64": "data:image/png;base64,QQ==",
            "heatmap_overlay_version": "5",
        },
    )
    out = _normalize_explainability(doc)
    assert out["heatmap_overlay_version"] == 5


def test_normalize_explainability_strips_invalid_overlay() -> None:
    doc = _DocStub(
        explainability_data={
            "regions": [],
            "feature_importance": [],
            "confidence_explanation": {},
            "source": "rules-only-fallback",
            "attention_overlay_base64": "   ",
        },
    )
    out = _normalize_explainability(doc)
    assert out["attention_overlay_base64"] is None
    assert out.get("heatmap_overlay_version") is None


def test_pipeline_build_explainability_rules_fallback() -> None:
    pipe = CheckVerificationPipeline.__new__(CheckVerificationPipeline)
    data = pipe._build_explainability_data(
        parsed={},
        evidence={"metadata": {"flags": ["x"]}},
        verdicts=["INCORRECT"],
        auth_score=0.33,
    )
    assert data["source"] == "rules-only-fallback"
    assert data.get("attention_overlay_base64") is None
    assert data["regions"] == []
    assert isinstance(data["feature_importance"], list) and data["feature_importance"]
    assert isinstance(data["confidence_explanation"], dict)
    assert isinstance(data.get("quality_metrics"), dict)


def test_pipeline_build_explainability_no_risk_no_attention() -> None:
    pipe = CheckVerificationPipeline.__new__(CheckVerificationPipeline)
    data = pipe._build_explainability_data(
        parsed={},
        evidence={"metadata": {}},
        verdicts=[],
        auth_score=0.95,
    )
    assert data["source"] == "rules-only-fallback"
    assert data.get("attention_overlay_base64") is None
    assert data["regions"] == []
    assert isinstance(data["feature_importance"], list) and data["feature_importance"]


def test_pipeline_build_explainability_rgb_overlay() -> None:
    pipe = CheckVerificationPipeline.__new__(CheckVerificationPipeline)
    row = [[255, 0, 0, 200] for _ in range(8)]
    rgba = [row for _ in range(8)]
    data = pipe._build_explainability_data(
        parsed={"image_data": {"attention_heatmap": rgba, "attention_quality": {"level": "high"}}},
        evidence={},
        verdicts=["X"],
        auth_score=0.5,
    )
    assert data["source"] == "vision+rules"
    assert data["regions"] == []
    assert data.get("attention_overlay_base64", "").startswith("data:image/png;base64,")
    assert data.get("heatmap_overlay_version") == 5
    assert isinstance(data.get("heatmap_legend_note"), str) and len(data["heatmap_legend_note"]) > 30
    assert "fallback_reason" not in data
    assert isinstance(data.get("overlay_reference_width"), int) and data["overlay_reference_width"] >= 8
    assert isinstance(data.get("overlay_reference_height"), int) and data["overlay_reference_height"] >= 8


def test_pipeline_build_explainability_semantic_fallback(tmp_path: Path) -> None:
    pipe = CheckVerificationPipeline.__new__(CheckVerificationPipeline)
    raster = tmp_path / "r.png"
    Image.new("RGB", (320, 200), (240, 240, 240)).save(raster)
    parsed = {
        "image_data": {
            "pages": [
                {
                    "page_number": 1,
                    "image_size": (320, 200),
                    "ocr_data": {
                        "left": [20, 60],
                        "top": [20, 80],
                        "width": [120, 140],
                        "height": [20, 20],
                        "conf": [80, 76],
                        "text": ["Сумма операции", "Банк отправителя"],
                    }
                }
            ]
        }
    }
    data = pipe._build_explainability_data(
        parsed=parsed,
        evidence={},
        verdicts=["UNKNOWN_PRODUCER"],
        auth_score=0.4,
        raster_path=raster,
    )
    assert data["source"] == "ocr-structure-fallback"
    assert data["attention_overlay_base64"].startswith("data:image/png;base64,")
    assert data.get("heatmap_overlay_version") == 5
    assert "heatmap_legend_note" in data and len(str(data["heatmap_legend_note"])) > 20
    assert isinstance(data.get("saliency_stats"), dict)
    assert isinstance(data.get("overlay_reference_width"), int) and data["overlay_reference_width"] >= 8
    assert isinstance(data.get("overlay_reference_height"), int) and data["overlay_reference_height"] >= 8
    raw = data["attention_overlay_base64"].split(",", 1)[1]
    img = Image.open(BytesIO(base64.standard_b64decode(raw))).convert("RGBA")
    alpha = np.array(img)[..., 3]
    assert alpha.max() > 5
    assert float(alpha.mean()) < float(alpha.max())
