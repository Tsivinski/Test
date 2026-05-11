"""Слой ML для визуальной проверки: ONNX и torch HybridVisionModel."""
from __future__ import annotations

import logging
import math
import os
import time
from pathlib import Path
from typing import Any

import numpy as np
import torch

from src.verification.verdict_registry import VerdictCode
from src.verification.visual_config import (
    get_ml_fake_align_threshold,
    get_ml_high_risk_fake_min,
    get_ml_high_risk_suspicious_min,
    get_ml_high_risk_requires_weak_signal,
    get_ml_model_version,
    get_ml_standalone_elevated_threshold,
    get_ml_standalone_fake_min_risk,
    get_ml_threshold_drift_warn_delta,
    get_visual_pdf_dpi,
)

logger = logging.getLogger(__name__)

VISUAL_HEURISTIC_SUBTYPES = frozenset(
    {
        VerdictCode.FAKE_PROOF_MODIFIED.value,
        VerdictCode.FAKE_PROOF_FONTS_NOT_MATCH.value,
        VerdictCode.FAKE_PROOF_WRONG_LOGO_POSITION.value,
    }
)
WEAK_SUPPORT_VERDICTS = frozenset(
    {
        VerdictCode.UNKNOWN_PRODUCER.value,
        VerdictCode.DATE_NOT_MATCH.value,
        VerdictCode.INCORRECT.value,
        VerdictCode.WRONG_STATUS.value,
        VerdictCode.WRONG_BYTES.value,
    }
)

_onnx_session: Any = None
_onnx_session_path: str | None = None
_torch_model: Any = None
_torch_model_path: str | None = None
_torch_model_best_thr: float | None = None
_torch_model_best_thr_path: str | None = None


def _get_onnx_session(model_path: str) -> Any:
    global _onnx_session, _onnx_session_path
    import onnxruntime as ort

    if _onnx_session is not None and _onnx_session_path == model_path:
        return _onnx_session
    _onnx_session = ort.InferenceSession(model_path, providers=["CPUExecutionProvider"])
    _onnx_session_path = model_path
    return _onnx_session


def _get_torch_model(model_path: str) -> Any:
    global _torch_model, _torch_model_path, _torch_model_best_thr, _torch_model_best_thr_path
    if _torch_model is not None and _torch_model_path == model_path:
        return _torch_model
    from src.ml.vision.vision_model import HybridVisionModel

    device = "cuda" if torch.cuda.is_available() else "cpu"
    model = HybridVisionModel.load_from_checkpoint(model_path, device=device)
    _torch_model = model
    _torch_model_path = model_path
    _torch_model_best_thr = None
    _torch_model_best_thr_path = model_path
    try:
        ck = torch.load(model_path, map_location="cpu", weights_only=False)
    except TypeError:
        ck = torch.load(model_path, map_location="cpu")
    except Exception:
        ck = None
    if isinstance(ck, dict) and ck.get("best_threshold_fake") is not None:
        try:
            _torch_model_best_thr = float(ck["best_threshold_fake"])
        except (TypeError, ValueError):
            _torch_model_best_thr = None
    return _torch_model


def _get_checkpoint_best_threshold(model_path: str) -> float | None:
    global _torch_model_best_thr, _torch_model_best_thr_path
    if _torch_model_best_thr_path != model_path:
        _get_torch_model(model_path)
    return _torch_model_best_thr


def _build_input_tensor(raster_path: Path | None, file_path: Path | None) -> torch.Tensor:
    from PIL import Image

    from src.ml.vision.image_preprocessor import preprocess_image, preprocess_pdf_page

    target: tuple[int, int] = (512, 512)
    if raster_path and raster_path.is_file():
        img = Image.open(raster_path).convert("RGB")
        return preprocess_image(img, target)
    if file_path and file_path.suffix.lower() == ".pdf" and file_path.is_file():
        t = preprocess_pdf_page(str(file_path), 0, dpi=get_visual_pdf_dpi(), target_size=target)
        if t is None:
            raise ValueError("preprocess_pdf_page returned None")
        return t
    raise ValueError("No raster or PDF path for visual ML")


def _infer_onnx(model_path: str, x: torch.Tensor) -> tuple[float, float]:
    sess = _get_onnx_session(model_path)
    inp_name = sess.get_inputs()[0].name
    arr = x.detach().cpu().numpy().astype(np.float32)
    outs = sess.run(None, {inp_name: arr})
    raw = np.array(outs[0]).reshape(-1)
    val = float(raw[0] if raw.size > 0 else 0.5)
    if val > 1.0 or val < 0.0:
        val = 1.0 / (1.0 + math.exp(-val))
    authenticity = max(0.0, min(1.0, val))
    fake_risk = 1.0 - authenticity
    return fake_risk, authenticity


def _infer_torch(model_path: str, x: torch.Tensor) -> tuple[float, float]:
    model = _get_torch_model(model_path)
    device = next(model.parameters()).device
    x = x.to(device)
    auth, _, _ = model.predict(x, return_attention=False)
    auth = float(auth)
    fake_risk = 1.0 - auth
    return fake_risk, auth


def _run_inference(model_path: Path, raster_path: Path | None, file_path: Path | None) -> tuple[float, float]:
    x = _build_input_tensor(raster_path, file_path)
    suffix = model_path.suffix.lower()
    if suffix == ".onnx":
        return _infer_onnx(str(model_path), x)
    if suffix in (".pth", ".pt"):
        return _infer_torch(str(model_path), x)
    raise ValueError(f"unsupported model suffix: {suffix}")


def merge_visual_ml_evidence(
    visual_evidence: dict[str, Any] | None,
    *,
    raster_path: Path | None = None,
    file_path: Path | None = None,
) -> dict[str, Any]:
    """
    Добавляет ml_layer: ONNX (.onnx) или checkpoint HybridVisionModel (.pth / .pt).
    Ожидается один скалярный выход «authenticity» в [0,1] (или логит с сигмоидой).
    """
    out: dict[str, Any] = dict(visual_evidence or {})
    model_path_raw = os.environ.get("VISUAL_ML_MODEL_PATH", "").strip()
    version = get_ml_model_version()

    if not model_path_raw:
        out["ml_layer"] = {
            "enabled": False,
            "model_path": None,
            "model_version": version,
            "fake_risk": None,
            "authenticity_score": None,
            "infer_ms": None,
            "elevated_risk": False,
            "note": (
                "Set VISUAL_ML_MODEL_PATH to a .onnx or .pth checkpoint; "
                "torch loads HybridVisionModel via vision_model.load_from_checkpoint."
            ),
        }
        return out

    mpath = Path(model_path_raw)
    if not mpath.is_file():
        out["ml_layer"] = {
            "enabled": True,
            "model_path": str(mpath),
            "model_version": version,
            "error": "model_file_not_found",
        }
        return out

    ml_layer: dict[str, Any] = {
        "enabled": True,
        "model_path": str(mpath),
        "model_version": version,
        "backend": "onnx" if mpath.suffix.lower() == ".onnx" else "torch",
        "elevated_risk": False,
        "standalone_fake_threshold_used": None,
        "checkpoint_best_threshold_fake": None,
    }
    t0 = time.perf_counter()
    try:
        fake_risk, auth = _run_inference(mpath, raster_path, file_path)
        ml_layer["fake_risk"] = round(float(fake_risk), 6)
        ml_layer["authenticity_score"] = round(float(auth), 6)
    except Exception as e:
        logger.warning("Visual ML inference failed: %s", e)
        ml_layer["error"] = str(e)
    ml_layer["infer_ms"] = round((time.perf_counter() - t0) * 1000.0, 2)
    if mpath.suffix.lower() in (".pth", ".pt"):
        ml_layer["checkpoint_best_threshold_fake"] = _get_checkpoint_best_threshold(str(mpath))
    out["ml_layer"] = ml_layer
    return out


def apply_visual_ml_fusion(verdicts: list[str], visual_evidence: dict[str, Any] | None) -> list[str]:
    """
    При высоком fake_risk и хотя бы одном визуальном подтипе FAKE — добавить FAKE_PROOF.
    Очень высокий fake_risk без эвристик: ml_layer.elevated_risk (новый вердикт не добавляется).
    """
    out = list(verdicts)
    ml = (visual_evidence or {}).get("ml_layer") or {}
    if not ml.get("enabled") or ml.get("error"):
        return out
    fake_risk = ml.get("fake_risk")
    if fake_risk is None:
        return out
    fake_risk = float(fake_risk)
    align_thr = get_ml_fake_align_threshold()
    solo_thr = get_ml_standalone_elevated_threshold()

    heur = VISUAL_HEURISTIC_SUBTYPES.intersection(out)
    if fake_risk >= align_thr and heur and VerdictCode.FAKE_PROOF.value not in out:
        out.append(VerdictCode.FAKE_PROOF.value)

    solo_fake_min = get_ml_standalone_fake_min_risk()
    high_risk_fake_min = get_ml_high_risk_fake_min()
    ckpt_best = ml.get("checkpoint_best_threshold_fake")
    try:
        ckpt_best_f = float(ckpt_best) if ckpt_best is not None else None
    except (TypeError, ValueError):
        ckpt_best_f = None
    if solo_fake_min is not None and ckpt_best_f is not None and abs(float(solo_fake_min) - ckpt_best_f) >= get_ml_threshold_drift_warn_delta():
        logger.warning(
            "VISUAL_ML_STANDALONE_FAKE_MIN=%.4f differs from checkpoint best_threshold_fake=%.4f",
            float(solo_fake_min),
            ckpt_best_f,
        )
    if high_risk_fake_min is None and ckpt_best_f is not None:
        ml["recommended_standalone_fake_threshold"] = ckpt_best_f
    ml["standalone_fake_threshold_used"] = float(high_risk_fake_min) if high_risk_fake_min is not None else None

    high_risk_suspicious_min = get_ml_high_risk_suspicious_min()
    ml["high_risk_suspicious_threshold_used"] = (
        float(high_risk_suspicious_min) if high_risk_suspicious_min is not None else None
    )
    weak_support = bool(WEAK_SUPPORT_VERDICTS.intersection(out))
    visual_notes = (visual_evidence or {}).get("visual_notes") or {}
    if isinstance(visual_notes, dict) and visual_notes.get("very_low_brightness"):
        weak_support = True
    require_guard = get_ml_high_risk_requires_weak_signal()
    ml["high_risk_requires_weak_signal"] = require_guard
    ml["high_risk_weak_support"] = weak_support
    # Dual-threshold policy:
    # - T_fake: только при support (guard) поднимаем до FAKE_PROOF.
    # - T_suspicious: высокий риск, но ниже fake-эскалации -> suspicious.
    if (
        high_risk_fake_min is not None
        and fake_risk >= high_risk_fake_min
        and VerdictCode.FAKE_PROOF.value not in out
        and (weak_support or not require_guard)
    ):
        out.append(VerdictCode.FAKE_PROOF.value)

    # Guard: suspicious-only ML signal only when FAKE verdict still absent.
    if (
        high_risk_suspicious_min is not None
        and fake_risk >= high_risk_suspicious_min
        and VerdictCode.FAKE_PROOF.value not in out
        and VerdictCode.ML_HIGH_FAKE_RISK.value not in out
        and (weak_support or not require_guard)
    ):
        out.append(VerdictCode.ML_HIGH_FAKE_RISK.value)

    ml["elevated_risk"] = bool(fake_risk >= solo_thr)
    return out
