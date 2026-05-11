#!/usr/bin/env python3
"""
Собирает hard-set для дообучения из batch CSV отчёта.

Hard-positive: fake, предсказан authentic.
Hard-negative: original, предсказан non-authentic.
"""
from __future__ import annotations

import argparse
import csv
import json
import shutil
from pathlib import Path


def _safe_copy(src: Path, dst: Path) -> None:
    dst.parent.mkdir(parents=True, exist_ok=True)
    if src.resolve() == dst.resolve():
        return
    shutil.copy2(src, dst)


def main() -> int:
    p = argparse.ArgumentParser(description="Build hardset from folder verify CSV")
    p.add_argument("--report", required=True, help="CSV report from batch_verify_receipt_folders.py")
    p.add_argument(
        "--out-dir",
        default="artifacts/hardset",
        help="Output directory with hard_positive/hard_negative",
    )
    p.add_argument(
        "--copy",
        action="store_true",
        help="Copy files into out-dir (иначе только manifest JSONL).",
    )
    args = p.parse_args()

    report = Path(args.report).resolve()
    out_dir = Path(args.out_dir).resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    man = out_dir / "hardset_manifest.jsonl"

    n_hp = 0
    n_hn = 0
    with report.open(encoding="utf-8") as fr, man.open("w", encoding="utf-8") as fw:
        for row in csv.DictReader(fr):
            path = Path(row["path"]).resolve()
            expected = row.get("folder_expected", "")
            pred = row.get("authenticity_status", "")
            if expected == "fake" and pred == "authentic":
                bucket = "hard_positive"
                n_hp += 1
            elif expected == "original" and pred != "authentic":
                bucket = "hard_negative"
                n_hn += 1
            else:
                continue
            rec = {
                "bucket": bucket,
                "path": str(path),
                "expected": expected,
                "predicted": pred,
                "ml_fake_risk": row.get("ml_fake_risk"),
                "bank": row.get("bank"),
                "producer": row.get("metadata_producer"),
                "security_risk_score": row.get("security_risk_score"),
                "verdicts": row.get("verdicts"),
            }
            fw.write(json.dumps(rec, ensure_ascii=False) + "\n")
            if args.copy and path.is_file():
                target = out_dir / bucket / path.name
                _safe_copy(path, target)

    print(f"hard_positive={n_hp}")
    print(f"hard_negative={n_hn}")
    print(f"manifest={man}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

