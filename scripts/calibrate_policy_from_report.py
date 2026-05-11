#!/usr/bin/env python3
"""Constrained dual-threshold calibration from batch report."""
from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path


def _to_float(raw: str | None) -> float:
    try:
        return float(raw or "")
    except ValueError:
        return -1.0


def _to_bool(raw: str | None) -> bool:
    return (raw or "").strip().lower() == "true"


def main() -> int:
    p = argparse.ArgumentParser(description="Calibrate strict policy from report")
    p.add_argument("--report", required=True, help="CSV report")
    p.add_argument(
        "--fp-original-non-authentic-rate-max",
        type=float,
        default=0.05,
        help="Constraint: max FP rate on originals (default: 0.05)",
    )
    p.add_argument(
        "--require-weak-support-for-fake",
        action="store_true",
        help="Escalate to fake only with ml_high_risk_weak_support=true",
    )
    p.add_argument(
        "--out-json",
        default="artifacts/strict_policy_calibration.json",
        help="Output JSON with candidate thresholds",
    )
    args = p.parse_args()

    rows = list(csv.DictReader(Path(args.report).open(encoding="utf-8")))
    fake = [r for r in rows if r.get("folder_expected") == "fake"]
    orig = [r for r in rows if r.get("folder_expected") == "original"]

    best = None
    points = []
    for t_fake_i in range(99, 79, -1):
        t_fake = t_fake_i / 100.0
        for t_susp_i in range(99, 59, -1):
            t_susp = t_susp_i / 100.0
            if t_susp > t_fake:
                continue
            fp = 0
            det_non_auth = 0
            det_strict = 0
            miss_as_auth = 0
            for r in orig:
                risk = _to_float(r.get("ml_fake_risk"))
                weak = _to_bool(r.get("ml_high_risk_weak_support"))
                pred_non_auth = False
                if risk >= t_fake and (weak or not args.require_weak_support_for_fake):
                    pred_non_auth = True
                elif risk >= t_susp:
                    pred_non_auth = True
                if pred_non_auth:
                    fp += 1
            for r in fake:
                risk = _to_float(r.get("ml_fake_risk"))
                weak = _to_bool(r.get("ml_high_risk_weak_support"))
                if risk >= t_fake and (weak or not args.require_weak_support_for_fake):
                    det_non_auth += 1
                    det_strict += 1
                elif risk >= t_susp:
                    det_non_auth += 1
                else:
                    miss_as_auth += 1
            recall_non_auth = det_non_auth / len(fake) if fake else 0.0
            recall_strict = det_strict / len(fake) if fake else 0.0
            miss_rate = miss_as_auth / len(fake) if fake else 0.0
            fp_rate = fp / len(orig) if orig else 0.0
            points.append(
                {
                    "t_fake": t_fake,
                    "t_suspicious": t_susp,
                    "fp_original_non_authentic": fp,
                    "fp_original_non_authentic_rate": fp_rate,
                    "recall_fake_non_authentic": recall_non_auth,
                    "recall_fake_strict": recall_strict,
                    "miss_fake_as_authentic": miss_rate,
                }
            )
            if fp_rate > args.fp_original_non_authentic_rate_max:
                continue
            if best is None or recall_strict > best["recall_fake_strict"]:
                best = points[-1]
            elif best is not None and recall_strict == best["recall_fake_strict"]:
                if recall_non_auth > best["recall_fake_non_authentic"]:
                    best = points[-1]

    out = {
        "constraints": {
            "fp_original_non_authentic_rate_max": args.fp_original_non_authentic_rate_max,
            "require_weak_support_for_fake": bool(args.require_weak_support_for_fake),
        },
        "best": best,
        "points": points,
    }
    out_path = Path(args.out_json).resolve()
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"out={out_path}")
    print(f"best={best}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

