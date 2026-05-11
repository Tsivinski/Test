#!/usr/bin/env python3
"""
Прогон всех PDF из каталогов «оригинал» / «фейк» через CheckVerificationPipeline
(тот же путь, что в API после загрузки).

Пишет CSV-отчёт и краткую сводку по совпадению с ожидаемой меткой папки.

Пример:
  ./venv/bin/python scripts/batch_verify_receipt_folders.py \\
    --original-dir "/path/Оригинал" --fake-dir "/path/Фейк" \\
    --report artifacts/folder_verify_report.csv
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import sys
import uuid
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[1]
if str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

# Регистрация моделей на Base до create_all
import src.models  # noqa: F401
from src.db.database import Base
from src.ml.vision.folder_dataset import load_folder_training_data
from src.models import Company, Document, User
from src.models.enums import AuthenticityStatus, ProcessingStatus
from src.verification.verdict_registry import VerdictCode
from src.verification.pipeline import CheckVerificationPipeline


@dataclass
class EvalKpi:
    fp_original_non_authentic: int
    fp_original_fake: int
    recall_fake_non_authentic: float
    recall_fake_strict: float
    miss_fake_as_authentic: float
    n_original: int
    n_fake: int


@dataclass
class SweepPoint:
    t_fake: float
    t_suspicious: float
    kpi: EvalKpi


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _alignment(expected_folder: str, status: str | None) -> str:
    """Насколько итог согласован с папкой (original / fake)."""
    if status is None:
        return "error"
    exp_orig = expected_folder == "original"
    if exp_orig:
        if status == AuthenticityStatus.AUTHENTIC.value:
            return "correct"
        if status == AuthenticityStatus.SUSPICIOUS.value:
            return "partial"
        if status == AuthenticityStatus.FAKE.value:
            return "wrong"
        return "partial"
    # expected fake
    if status == AuthenticityStatus.FAKE.value:
        return "correct"
    if status == AuthenticityStatus.SUSPICIOUS.value:
        return "partial"
    if status == AuthenticityStatus.AUTHENTIC.value:
        return "wrong"
    return "partial"


def _calc_kpi(rows: list[dict[str, str]]) -> EvalKpi:
    n_original = sum(1 for r in rows if r.get("folder_expected") == "original")
    n_fake = sum(1 for r in rows if r.get("folder_expected") == "fake")
    fp_original_non_authentic = sum(
        1
        for r in rows
        if r.get("folder_expected") == "original"
        and r.get("authenticity_status") != AuthenticityStatus.AUTHENTIC.value
    )
    fp_original_fake = sum(
        1
        for r in rows
        if r.get("folder_expected") == "original"
        and r.get("authenticity_status") == AuthenticityStatus.FAKE.value
    )
    det_non_auth = sum(
        1
        for r in rows
        if r.get("folder_expected") == "fake"
        and r.get("authenticity_status") in (AuthenticityStatus.FAKE.value, AuthenticityStatus.SUSPICIOUS.value)
    )
    det_strict = sum(
        1
        for r in rows
        if r.get("folder_expected") == "fake"
        and r.get("authenticity_status") == AuthenticityStatus.FAKE.value
    )
    miss_fake_as_auth = sum(
        1
        for r in rows
        if r.get("folder_expected") == "fake"
        and r.get("authenticity_status") == AuthenticityStatus.AUTHENTIC.value
    )
    return EvalKpi(
        fp_original_non_authentic=fp_original_non_authentic,
        fp_original_fake=fp_original_fake,
        recall_fake_non_authentic=(det_non_auth / n_fake) if n_fake else 0.0,
        recall_fake_strict=(det_strict / n_fake) if n_fake else 0.0,
        miss_fake_as_authentic=(miss_fake_as_auth / n_fake) if n_fake else 0.0,
        n_original=n_original,
        n_fake=n_fake,
    )


def _parse_json_list(raw: str) -> list[str]:
    try:
        obj = json.loads(raw) if raw else []
        return obj if isinstance(obj, list) else []
    except json.JSONDecodeError:
        return []


def _sweep_standalone_threshold(
    rows: list[dict[str, str]],
    fp_rate_max: float | None = None,
) -> tuple[dict[str, float] | None, EvalKpi | None, list[dict[str, float]]]:
    """
    Подбор двух порогов:
      - VISUAL_ML_HIGH_RISK_FAKE_MIN (T_fake)
      - VISUAL_ML_HIGH_RISK_SUSPICIOUS_MIN (T_suspicious)
    при ограничении по FP на оригиналах.
    """
    fake_candidates = [x / 100.0 for x in range(99, 79, -1)]  # 0.99 ... 0.80
    susp_candidates = [x / 100.0 for x in range(99, 59, -1)]  # 0.99 ... 0.60
    best_pair: dict[str, float] | None = None
    best_kpi: EvalKpi | None = None
    points: list[dict[str, float]] = []

    for t_fake in fake_candidates:
        for t_susp in susp_candidates:
            if t_susp > t_fake:
                continue
            simulated: list[dict[str, str]] = []
            for r in rows:
                rr = dict(r)
                try:
                    fake_risk = float(rr.get("ml_fake_risk") or "")
                except ValueError:
                    fake_risk = -1.0

                verdicts = _parse_json_list(rr.get("verdicts", ""))
                has_fake = VerdictCode.FAKE_PROOF.value in verdicts
                weak_support = (rr.get("ml_high_risk_weak_support") or "").strip().lower() == "true"
                if not has_fake and weak_support and fake_risk >= t_fake:
                    rr["authenticity_status"] = AuthenticityStatus.FAKE.value
                elif not has_fake and weak_support and fake_risk >= t_susp:
                    rr["authenticity_status"] = AuthenticityStatus.SUSPICIOUS.value
                simulated.append(rr)

            kpi = _calc_kpi(simulated)
            fp_rate = (kpi.fp_original_non_authentic / kpi.n_original) if kpi.n_original else 0.0
            points.append(
                {
                    "t_fake": t_fake,
                    "t_suspicious": t_susp,
                    "fp_original_non_authentic": float(kpi.fp_original_non_authentic),
                    "fp_original_non_authentic_rate": fp_rate,
                    "recall_fake_non_authentic": kpi.recall_fake_non_authentic,
                    "recall_fake_strict": kpi.recall_fake_strict,
                    "miss_fake_as_authentic": kpi.miss_fake_as_authentic,
                }
            )

            if fp_rate_max is not None and fp_rate > fp_rate_max:
                continue
            if best_kpi is None:
                best_pair = {"t_fake": t_fake, "t_suspicious": t_susp}
                best_kpi = kpi
                continue
            if kpi.recall_fake_strict > best_kpi.recall_fake_strict:
                best_pair = {"t_fake": t_fake, "t_suspicious": t_susp}
                best_kpi = kpi
                continue
            if (
                kpi.recall_fake_strict == best_kpi.recall_fake_strict
                and kpi.recall_fake_non_authentic > best_kpi.recall_fake_non_authentic
            ):
                best_pair = {"t_fake": t_fake, "t_suspicious": t_susp}
                best_kpi = kpi

    return best_pair, best_kpi, points


def main() -> int:
    p = argparse.ArgumentParser(description="Пакетная проверка чеков из двух папок")
    p.add_argument(
        "--original-dir",
        default=os.environ.get("RECEIPT_TRAIN_ORIG_DIR"),
        help="Каталог оригинальных PDF",
    )
    p.add_argument(
        "--fake-dir",
        default=os.environ.get("RECEIPT_TRAIN_FAKE_DIR"),
        help="Каталог фейковых PDF",
    )
    p.add_argument(
        "--report",
        default=str(Path("artifacts") / "folder_verify_report.csv"),
        help="Путь к CSV-отчёту",
    )
    p.add_argument(
        "--db",
        default=str(Path("artifacts") / "batch_verify_run.sqlite"),
        help="Временная SQLite для прогона (пересоздаётся)",
    )
    p.add_argument(
        "--storage",
        default=str(Path("artifacts") / "batch_verify_storage"),
        help="Корень хранилища превью (thumbnails)",
    )
    p.add_argument(
        "--share-company",
        action="store_true",
        help="Одна компания на весь прогон (как раньше). Иначе для каждого PDF своя компания — "
        "иначе этап дубликатов даёт массовые ложные PROOF_EXISTS между разными чеками.",
    )
    p.add_argument(
        "--sweep-standalone-threshold",
        action="store_true",
        help="После прогона выполнить sweep по порогу VISUAL_ML_HIGH_RISK_SUSPICIOUS_MIN "
        "и подсказать лучший порог при FP(original_non_authentic)=0.",
    )
    p.add_argument(
        "--require-fp-original-non-authentic-max",
        type=int,
        default=None,
        help="Quality gate: максимум FP на оригиналах (non-authentic). Пример: 0",
    )
    p.add_argument(
        "--require-recall-fake-non-authentic-min",
        type=float,
        default=None,
        help="Quality gate: минимум recall по фейкам (fake+suspicious). Пример: 0.8",
    )
    p.add_argument(
        "--require-recall-fake-strict-min",
        type=float,
        default=None,
        help="Quality gate: минимум recall по фейкам со статусом fake. Пример: 0.4",
    )
    p.add_argument(
        "--require-miss-fake-as-authentic-max",
        type=float,
        default=None,
        help="Quality gate: максимум доли fake->authentic. Пример: 0.6",
    )
    p.add_argument(
        "--require-fp-original-non-authentic-rate-max",
        type=float,
        default=None,
        help="Quality gate: максимум доли FP на оригиналах (0..1). Пример: 0.05",
    )
    p.add_argument(
        "--active-learning-out",
        default="",
        help="Путь к JSONL с fake_missed_as_authentic для retrain pool (опционально).",
    )
    p.add_argument(
        "--sweep-out",
        default="",
        help="Путь к JSON с точками constrained-sweep (опционально).",
    )
    args = p.parse_args()

    orig = args.original_dir
    fake = args.fake_dir
    if not orig or not fake:
        print("Задайте --original-dir и --fake-dir (или RECEIPT_TRAIN_* в окружении).", file=sys.stderr)
        return 2

    data = load_folder_training_data(orig, fake, min_examples=1)
    if not data:
        print("Не удалось загрузить список PDF из папок.", file=sys.stderr)
        return 2

    pdf_paths, labels, _ = data
    pairs: list[tuple[Path, str]] = []
    for path_str, lab in zip(pdf_paths, labels, strict=True):
        folder = "original" if lab == 1.0 else "fake"
        pairs.append((Path(path_str).resolve(), folder))

    # ML: подхватить обученную модель, если лежит в артефактах
    default_pt = Path("artifacts/receipt_vision.pt")
    if default_pt.is_file() and not os.environ.get("VISUAL_ML_MODEL_PATH"):
        os.environ["VISUAL_ML_MODEL_PATH"] = str(default_pt.resolve())

    db_path = Path(args.db).resolve()
    db_path.parent.mkdir(parents=True, exist_ok=True)
    if db_path.exists():
        db_path.unlink()

    storage_root = Path(args.storage).resolve()
    storage_root.mkdir(parents=True, exist_ok=True)

    engine = create_engine(f"sqlite:///{db_path}", echo=False)
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine)
    db = Session()

    shared_company: Company | None = None
    shared_user: User | None = None
    if args.share_company:
        shared_company = Company(name="BatchVerify", is_active=True)
        db.add(shared_company)
        db.commit()
        db.refresh(shared_company)
        shared_user = User(
            email="batch_verify@local.invalid",
            password_hash="!",
            company_id=shared_company.id,
            role="user",
            is_active=True,
        )
        db.add(shared_user)
        db.commit()
        db.refresh(shared_user)

    report_path = Path(args.report).resolve()
    report_path.parent.mkdir(parents=True, exist_ok=True)

    pipe = CheckVerificationPipeline(db, storage_root=storage_root)

    fieldnames = [
        "path",
        "folder_expected",
        "authenticity_status",
        "authenticity_score",
        "verdicts",
        "bank",
        "status_text",
        "text_len",
        "security_risk_score",
        "security_red_flags_count",
        "metadata_producer",
        "ml_fake_risk",
        "ml_authenticity_score",
        "ml_elevated_risk",
        "ml_backend",
        "ml_checkpoint_best_threshold_fake",
        "ml_recommended_standalone_fake_threshold",
        "ml_high_risk_weak_support",
        "ml_error",
        "alignment",
        "status",
        "error",
    ]
    counts = Counter()
    n = len(pairs)
    print(
        f"Всего файлов: {n} | БД: {db_path} | storage: {storage_root} | "
        f"isolate_company={not args.share_company}",
        flush=True,
    )
    if os.environ.get("VISUAL_ML_MODEL_PATH"):
        print(f"VISUAL_ML_MODEL_PATH={os.environ['VISUAL_ML_MODEL_PATH']}", flush=True)

    with report_path.open("w", newline="", encoding="utf-8") as fcsv:
        w = csv.DictWriter(fcsv, fieldnames=fieldnames)
        w.writeheader()

        for i, (abs_pdf, folder) in enumerate(pairs, start=1):
            doc_id = f"bv_{uuid.uuid4().hex[:24]}"
            err: str | None = None
            auth_st: str | None = None
            auth_sc: str | None = None
            verdicts_s = ""
            ml_fake_risk_s = ""
            ml_auth_s = ""
            ml_elevated_s = ""
            ml_backend_s = ""
            ml_ckpt_thr_s = ""
            ml_rec_thr_s = ""
            ml_high_risk_weak_support_s = ""
            ml_error_s = ""
            bank_s = ""
            status_text_s = ""
            text_len_s = ""
            security_risk_s = ""
            security_red_flags_s = ""
            producer_s = ""
            proc_status = ""
            try:
                fh = _sha256_file(abs_pdf)
                if args.share_company:
                    assert shared_user is not None and shared_company is not None
                    uid = shared_user.id
                    cid = shared_company.id
                else:
                    iso_co = Company(name=f"BatchVerify_{i}", is_active=True)
                    db.add(iso_co)
                    db.commit()
                    db.refresh(iso_co)
                    iso_u = User(
                        email=f"{doc_id}@batch-verify.local",
                        password_hash="!",
                        company_id=iso_co.id,
                        role="user",
                        is_active=True,
                    )
                    db.add(iso_u)
                    db.commit()
                    db.refresh(iso_u)
                    uid = iso_u.id
                    cid = iso_co.id

                doc = Document(
                    document_id=doc_id,
                    user_id=uid,
                    company_id=cid,
                    filename=abs_pdf.name,
                    original_filename=abs_pdf.name,
                    file_path=str(abs_pdf),
                    file_size=abs_pdf.stat().st_size,
                    file_hash=fh,
                    status=ProcessingStatus.PENDING.value,
                )
                db.add(doc)
                db.commit()
                db.refresh(doc)

                pipe.run(doc, abs_pdf)
                db.refresh(doc)
                proc_status = doc.status
                auth_st = doc.authenticity_status
                auth_sc = str(doc.authenticity_score) if doc.authenticity_score is not None else ""
                details = doc.authenticity_details or {}
                verdicts_s = json.dumps(details.get("verdicts") or [], ensure_ascii=False)
                ext = doc.extraction_summary or {}
                evidence = ext.get("evidence") if isinstance(ext, dict) else {}
                visual = evidence.get("visual") if isinstance(evidence, dict) else {}
                parse = evidence.get("parse") if isinstance(evidence, dict) else {}
                metadata_ev = evidence.get("metadata") if isinstance(evidence, dict) else {}
                semantic_ev = evidence.get("semantic") if isinstance(evidence, dict) else {}
                if isinstance(parse, dict):
                    pd = parse.get("parsed_data")
                    if isinstance(pd, dict):
                        bank_s = str(pd.get("bank") or "")
                        status_text_s = str(pd.get("status") or semantic_ev.get("status_text") or "")
                        try:
                            text_len_s = str(len((pd.get("text_data") or {}).get("full_text") or ""))
                        except Exception:
                            text_len_s = ""
                        sec = pd.get("security_data") or {}
                        if isinstance(sec, dict):
                            if sec.get("risk_score") is not None:
                                security_risk_s = str(sec.get("risk_score"))
                            rf = sec.get("red_flags") or []
                            security_red_flags_s = str(len(rf)) if isinstance(rf, list) else ""
                        meta = pd.get("metadata") or {}
                        if isinstance(meta, dict):
                            producer_s = str(meta.get("producer") or "")
                if isinstance(metadata_ev, dict) and not producer_s:
                    md = metadata_ev.get("metadata") or {}
                    if isinstance(md, dict):
                        producer_s = str(md.get("producer") or "")
                ml = visual.get("ml_layer") if isinstance(visual, dict) else {}
                if isinstance(ml, dict):
                    if ml.get("fake_risk") is not None:
                        ml_fake_risk_s = str(ml.get("fake_risk"))
                    if ml.get("authenticity_score") is not None:
                        ml_auth_s = str(ml.get("authenticity_score"))
                    if ml.get("elevated_risk") is not None:
                        ml_elevated_s = str(bool(ml.get("elevated_risk"))).lower()
                    if ml.get("backend"):
                        ml_backend_s = str(ml.get("backend"))
                    if ml.get("checkpoint_best_threshold_fake") is not None:
                        ml_ckpt_thr_s = str(ml.get("checkpoint_best_threshold_fake"))
                    if ml.get("recommended_standalone_fake_threshold") is not None:
                        ml_rec_thr_s = str(ml.get("recommended_standalone_fake_threshold"))
                    if ml.get("high_risk_weak_support") is not None:
                        ml_high_risk_weak_support_s = str(bool(ml.get("high_risk_weak_support"))).lower()
                    if ml.get("error"):
                        ml_error_s = str(ml.get("error"))
            except Exception as e:
                err = str(e)
                proc_status = ProcessingStatus.FAILED.value
                db.rollback()

            align = _alignment(folder, auth_st) if err is None else "error"
            counts[align] += 1

            w.writerow(
                {
                    "path": str(abs_pdf),
                    "folder_expected": folder,
                    "authenticity_status": auth_st or "",
                    "authenticity_score": auth_sc or "",
                    "verdicts": verdicts_s,
                    "bank": bank_s,
                    "status_text": status_text_s,
                    "text_len": text_len_s,
                    "security_risk_score": security_risk_s,
                    "security_red_flags_count": security_red_flags_s,
                    "metadata_producer": producer_s,
                    "ml_fake_risk": ml_fake_risk_s,
                    "ml_authenticity_score": ml_auth_s,
                    "ml_elevated_risk": ml_elevated_s,
                    "ml_backend": ml_backend_s,
                    "ml_checkpoint_best_threshold_fake": ml_ckpt_thr_s,
                    "ml_recommended_standalone_fake_threshold": ml_rec_thr_s,
                    "ml_high_risk_weak_support": ml_high_risk_weak_support_s,
                    "ml_error": ml_error_s,
                    "alignment": align,
                    "status": proc_status,
                    "error": err or "",
                }
            )
            fcsv.flush()

            if i % 20 == 0 or i == n:
                print(f"[{i}/{n}] last={abs_pdf.name!r} -> {auth_st!r} ({align})", flush=True)

    db.close()

    print("\n=== Сводка (ожидание vs итог) ===", flush=True)
    for k in ("correct", "partial", "wrong", "error"):
        if k in counts:
            print(f"  {k}: {counts[k]}", flush=True)

    exit_code = 0
    # Доп. разрезы по CSV (после закрытия writer)
    try:
        with report_path.open(encoding="utf-8") as fr:
            rows = list(csv.DictReader(fr))
        kpi = _calc_kpi(rows)

        by_folder_status: dict[str, Counter] = {"original": Counter(), "fake": Counter()}
        for row in rows:
            fe = row["folder_expected"]
            if fe in by_folder_status:
                by_folder_status[fe][row["authenticity_status"]] += 1

        print("\nKPI под целевую задачу:", flush=True)
        print(f"  FP_original_non_authentic: {kpi.fp_original_non_authentic}/{kpi.n_original}", flush=True)
        print(f"  FP_original_fake: {kpi.fp_original_fake}/{kpi.n_original}", flush=True)
        print(
            f"  Recall_fake_non_authentic: {kpi.recall_fake_non_authentic:.4f} ({kpi.n_fake} fake docs)",
            flush=True,
        )
        print(f"  Recall_fake_strict: {kpi.recall_fake_strict:.4f}", flush=True)
        print(f"  Miss_fake_as_authentic: {kpi.miss_fake_as_authentic:.4f}", flush=True)

        print("\nПо папке × authenticity_status:", flush=True)
        for fe in ("original", "fake"):
            print(f"  {fe}: {dict(by_folder_status[fe])}", flush=True)

        # Сигнальное покрытие для диагностики
        sig = {
            "ml_fake_risk_non_empty": sum(1 for r in rows if (r.get("ml_fake_risk") or "").strip() != ""),
            "verdicts_non_empty": sum(1 for r in rows if len(_parse_json_list(r.get("verdicts", ""))) > 0),
            "security_red_flags_non_zero": sum(
                1
                for r in rows
                if (r.get("security_red_flags_count") or "").strip() not in ("", "0")
            ),
        }
        print("\nSignal coverage:", flush=True)
        for k, v in sig.items():
            print(f"  {k}: {v}/{len(rows)}", flush=True)

        orig_errors = [
            r["path"]
            for r in rows
            if r.get("folder_expected") == "original"
            and r.get("authenticity_status") != AuthenticityStatus.AUTHENTIC.value
        ]
        fake_miss = [
            r["path"]
            for r in rows
            if r.get("folder_expected") == "fake"
            and r.get("authenticity_status") == AuthenticityStatus.AUTHENTIC.value
        ]
        print("\nПримеры ошибок:", flush=True)
        print(f"  original_non_authentic: {len(orig_errors)}", flush=True)
        for pth in orig_errors[:10]:
            print(f"    - {pth}", flush=True)
        print(f"  fake_missed_as_authentic: {len(fake_miss)}", flush=True)
        for pth in fake_miss[:10]:
            print(f"    - {pth}", flush=True)

        if args.sweep_standalone_threshold:
            fp_rate_max = args.require_fp_original_non_authentic_rate_max
            if fp_rate_max is None and args.require_fp_original_non_authentic_max is not None and kpi.n_original > 0:
                fp_rate_max = args.require_fp_original_non_authentic_max / kpi.n_original
            best_pair, best_kpi, sweep_points = _sweep_standalone_threshold(rows, fp_rate_max=fp_rate_max)
            print("\nSweep dual-threshold policy (T_fake, T_suspicious):", flush=True)
            if best_pair is None or best_kpi is None:
                print("  Не найдена пара порогов в заданной зоне FP.", flush=True)
            else:
                print(
                    f"  Рекомендуемые пороги: T_fake={best_pair['t_fake']:.2f}, "
                    f"T_suspicious={best_pair['t_suspicious']:.2f}",
                    flush=True,
                )
                print(
                    "  KPI @recommended: "
                    f"FP_original_non_authentic={best_kpi.fp_original_non_authentic}, "
                    f"Recall_fake_non_authentic={best_kpi.recall_fake_non_authentic:.4f}, "
                    f"Recall_fake_strict={best_kpi.recall_fake_strict:.4f}, "
                    f"Miss_fake_as_authentic={best_kpi.miss_fake_as_authentic:.4f}",
                    flush=True,
                )
            if args.sweep_out:
                out_path = Path(args.sweep_out).resolve()
                out_path.parent.mkdir(parents=True, exist_ok=True)
                out_payload = {
                    "best_thresholds": best_pair,
                    "points": sweep_points,
                }
                out_path.write_text(json.dumps(out_payload, ensure_ascii=False, indent=2), encoding="utf-8")
                print(f"  Sweep JSON: {out_path}", flush=True)

        if args.active_learning_out:
            out_al = Path(args.active_learning_out).resolve()
            out_al.parent.mkdir(parents=True, exist_ok=True)
            with out_al.open("w", encoding="utf-8") as fw:
                for r in fake_miss:
                    # enriched payload для retrain pool
                    full = next((x for x in rows if x.get("path") == r), None)
                    if not full:
                        continue
                    payload = {
                        "path": full.get("path"),
                        "expected_label": "fake",
                        "predicted_status": full.get("authenticity_status"),
                        "ml_fake_risk": full.get("ml_fake_risk"),
                        "bank": full.get("bank"),
                        "metadata_producer": full.get("metadata_producer"),
                        "security_risk_score": full.get("security_risk_score"),
                        "verdicts": _parse_json_list(full.get("verdicts", "")),
                    }
                    fw.write(json.dumps(payload, ensure_ascii=False) + "\n")
            print(f"\nActive-learning pool written: {out_al}", flush=True)

        gate_errors: list[str] = []
        if args.require_fp_original_non_authentic_max is not None:
            if kpi.fp_original_non_authentic > args.require_fp_original_non_authentic_max:
                gate_errors.append(
                    "FP_original_non_authentic="
                    f"{kpi.fp_original_non_authentic} > {args.require_fp_original_non_authentic_max}"
                )
        if args.require_fp_original_non_authentic_rate_max is not None:
            fp_rate = (kpi.fp_original_non_authentic / kpi.n_original) if kpi.n_original else 0.0
            if fp_rate > args.require_fp_original_non_authentic_rate_max:
                gate_errors.append(
                    "FP_original_non_authentic_rate="
                    f"{fp_rate:.4f} > {args.require_fp_original_non_authentic_rate_max:.4f}"
                )
        if args.require_recall_fake_non_authentic_min is not None:
            if kpi.recall_fake_non_authentic < args.require_recall_fake_non_authentic_min:
                gate_errors.append(
                    "Recall_fake_non_authentic="
                    f"{kpi.recall_fake_non_authentic:.4f} < {args.require_recall_fake_non_authentic_min:.4f}"
                )
        if args.require_recall_fake_strict_min is not None:
            if kpi.recall_fake_strict < args.require_recall_fake_strict_min:
                gate_errors.append(
                    "Recall_fake_strict="
                    f"{kpi.recall_fake_strict:.4f} < {args.require_recall_fake_strict_min:.4f}"
                )
        if args.require_miss_fake_as_authentic_max is not None:
            if kpi.miss_fake_as_authentic > args.require_miss_fake_as_authentic_max:
                gate_errors.append(
                    "Miss_fake_as_authentic="
                    f"{kpi.miss_fake_as_authentic:.4f} > {args.require_miss_fake_as_authentic_max:.4f}"
                )
        if gate_errors:
            exit_code = 3
            print("\nQUALITY GATE: FAILED", flush=True)
            for msg in gate_errors:
                print(f"  - {msg}", flush=True)
        else:
            if (
                args.require_fp_original_non_authentic_max is not None
                or args.require_fp_original_non_authentic_rate_max is not None
                or args.require_recall_fake_non_authentic_min is not None
                or args.require_recall_fake_strict_min is not None
                or args.require_miss_fake_as_authentic_max is not None
            ):
                print("\nQUALITY GATE: PASSED", flush=True)
    except OSError:
        pass

    print(f"Отчёт: {report_path}", flush=True)
    return exit_code


if __name__ == "__main__":
    sys.exit(main())
