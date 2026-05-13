"""Семантическая салентность H×W для тепловой карты (OCR + реквизиты + печати по растру)."""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import cv2
import numpy as np
from PIL import Image, ImageFilter


_KEYWORD_RE = re.compile(
    r"(сумм|выполнен|квитанц|идентификатор|перевод|сбп|комисси|реквизит|"
    r"получател|отправител|телефон|банк|дата|время|фио|счёт|счет|статус|операц|"
    r"авторизац|номер|исх|печат|подпис|документ|исполн|заявл|электрон|поручен|"
    r"тариф|ознаком|проверен|бик|псб|рознич|системе|прост)",
    re.I,
)
_DATE_RE = re.compile(r"\b\d{2}\.\d{2}\.\d{4}\b")
_TIME_RE = re.compile(r"\b\d{2}:\d{2}\b")
_PHONE_RE = re.compile(r"\+7[\s\d\-()]{9,}")
_MONEY_RE = re.compile(r"\d[\d\s\u00a0.,]*\s*(₽|руб|RUB|BYN|USD|EUR)", re.I)
_LONG_ID_RE = re.compile(r"\b[A-Za-z0-9\-]{12,}\b")

# Tesseract часто даёт conf=0 для мелкого текста в печатях — не отбрасываем такие слова при наличии букв.
_TESS_CONF_FLOOR = 22.0
_LETTER_IN_TOKEN_RE = re.compile(r"[\wА-Яа-яЁё]", re.UNICODE)

# Нормализация яркости: p97 мягче p95 — хвост печати/низкого conf не «гаснет».
_SALIENCY_NORM_PERCENTILE = 97.0


def _token_has_letter(t: str) -> bool:
    return bool(_LETTER_IN_TOKEN_RE.search(str(t)))


# Синтетические PDF (gapset) и отладочные подписи не должны попадать в семантическую маску.
_OVERLAY_NOISE_FULLMATCH: tuple[re.Pattern[str], ...] = (
    re.compile(r"TARGET:[A-Z0-9_]+"),
    re.compile(r"MODIFIED\s+DOCUMENT\s+TEST\s+OVERLAY", re.I),
)
_OCR_LINE_DEBUG_PHRASE = re.compile(
    r"MODIFIED\s+DOCUMENT\s+TEST\s+OVERLAY",
    re.I,
)
# Gapset: mutate_overlay_text(..., "TARGET:VERDICT_CODE") — Tesseract режет на несколько text[].
_OCR_LINE_TARGET_GAPSET = re.compile(r"TARGET\s*:\s*[A-Z0-9_]+", re.I)
_FAKE_PROOF_GAPSET_TOKEN = re.compile(r"^FAKE_PROOF_[A-Z0-9_]+$", re.I)


def _is_overlay_noise_token(t: str) -> bool:
    s = str(t).strip()
    if not s:
        return True
    for pat in _OVERLAY_NOISE_FULLMATCH:
        if pat.fullmatch(s):
            return True
    return False


def _is_gapset_target_noise_token(t: str) -> bool:
    """Токены/фрагменты синтетической подписи TARGET:… (OCR не всегда даёт один text[])."""
    s = str(t).strip()
    if not s:
        return True
    if s.upper().startswith("TARGET:") or s.upper() == "TARGET":
        return True
    if _FAKE_PROOF_GAPSET_TOKEN.fullmatch(s):
        return True
    return False


def _ocr_gapset_target_line_keys(o: dict[str, Any]) -> set[tuple[int, int, int]]:
    """Строки, где склейка токенов даёт TARGET:VERDICT (как в gapset)."""
    text = o.get("text") or []
    if not isinstance(text, list):
        return set()
    by_line: dict[tuple[int, int, int], list[tuple[int, str]]] = {}
    n = len(text)
    for i in range(n):
        t = str(text[i] or "").strip()
        if not t:
            continue
        k = _line_key(o, i)
        by_line.setdefault(k, []).append((i, t))
    bad: set[tuple[int, int, int]] = set()
    for k, parts in by_line.items():
        parts_sorted = sorted(parts, key=lambda x: x[0])
        joined = " ".join(p[1] for p in parts_sorted)
        joined = re.sub(r"\s+", " ", joined.strip())
        compact = re.sub(r"\s+", "", joined)
        if _OCR_LINE_TARGET_GAPSET.search(joined) or _OCR_LINE_TARGET_GAPSET.search(compact):
            bad.add(k)
    return bad


def _ocr_debug_overlay_line_keys(o: dict[str, Any]) -> set[tuple[int, int, int]]:
    """
    Строки tesseract, в которых при склейке токенов получается отладочная фраза gapset
    (слова OCR идут отдельными text[]).
    """
    text = o.get("text") or []
    if not isinstance(text, list):
        return set()
    by_line: dict[tuple[int, int, int], list[tuple[int, str]]] = {}
    n = len(text)
    for i in range(n):
        t = str(text[i] or "").strip()
        if not t:
            continue
        k = _line_key(o, i)
        by_line.setdefault(k, []).append((i, t))
    bad: set[tuple[int, int, int]] = set()
    for k, parts in by_line.items():
        parts_sorted = sorted(parts, key=lambda x: x[0])
        joined = " ".join(p[1] for p in parts_sorted)
        joined = re.sub(r"\s+", " ", joined.strip())
        if _OCR_LINE_DEBUG_PHRASE.search(joined):
            bad.add(k)
    return bad


def _norm_anchor(s: str) -> str:
    t = re.sub(r"\s+", " ", str(s).strip().lower())
    return t


def _digits_only(s: str) -> str:
    return re.sub(r"\D", "", s)


def _collect_parsed_anchors(parsed: dict[str, Any]) -> list[str]:
    out: list[str] = []
    if not isinstance(parsed, dict):
        return out
    for k in ("amount", "date", "receipt_number", "bank", "status", "check_number"):
        v = parsed.get(k)
        if v is None or v == "":
            continue
        s = _norm_anchor(str(v))
        if len(s) >= 2:
            out.append(s)
        for part in re.split(r"[\s,;]+", str(v)):
            p = part.strip()
            if len(p) >= 4:
                out.append(_norm_anchor(p))
    seen: set[str] = set()
    uniq: list[str] = []
    for a in out:
        if a not in seen and len(a) >= 2:
            seen.add(a)
            uniq.append(a)
    return uniq[:40]


def _line_key(ocr: dict[str, Any], i: int) -> tuple[int, int, int]:
    def _ig(key: str, default: int = 0) -> int:
        seq = ocr.get(key) or []
        if i < len(seq):
            try:
                return int(seq[i])
            except (TypeError, ValueError):
                return default
        return default

    return (_ig("block_num"), _ig("par_num"), _ig("line_num"))


def _word_weight(t: str, c: float, anchors: list[str]) -> float:
    if c <= 28:
        wt = 0.07 + 0.34 * min(1.0, c / 100.0)
    else:
        wt = 0.22 + 0.52 * min(1.0, c / 100.0)
    if _KEYWORD_RE.search(t):
        wt += 0.28
    if _DATE_RE.search(t) or _TIME_RE.search(t):
        wt += 0.18
    if _PHONE_RE.search(t):
        wt += 0.2
    if _MONEY_RE.search(t):
        wt += 0.22
    if _LONG_ID_RE.search(t):
        wt += 0.15
    t_norm = _norm_anchor(t)
    for a in anchors:
        if len(a) >= 3 and a in t_norm:
            wt += 0.26
            break
        if len(a) >= 5 and a in t_norm.replace(" ", ""):
            wt += 0.22
            break
    return float(wt)


def _propagate_tesseract_lines(words: list[dict[str, Any]], o: dict[str, Any]) -> None:
    line_max: dict[tuple[int, int, int], float] = {}
    for wd in words:
        k = wd["line_key"]
        line_max[k] = max(line_max.get(k, 0.0), wd["wt"])
    lam = 0.9
    for wd in words:
        k = wd["line_key"]
        wd["wt"] = max(wd["wt"], lam * line_max.get(k, wd["wt"]))


def _propagate_visual_rows(words: list[dict[str, Any]], h: int) -> None:
    """Кластеры по y_center: одна визуальная строка квитанции (две колонки)."""
    if len(words) < 2:
        return
    yc = np.array([0.5 * (w["y1"] + w["y2"]) for w in words], dtype=np.float64)
    tol = max(4.0, 0.014 * float(h))
    stamp_tol = max(tol, 0.022 * float(h))
    clusters: list[list[int]] = []
    for idx in np.argsort(yc):
        yv = float(yc[int(idx)])
        placed = False
        use_tol = stamp_tol if yv > 0.58 * float(h) else tol
        for cl in clusters:
            my = float(np.mean(yc[cl]))
            if abs(yv - my) <= use_tol:
                cl.append(int(idx))
                placed = True
                break
        if not placed:
            clusters.append([int(idx)])
    for cl in clusters:
        mx_w = max(words[i]["wt"] for i in cl)
        y_mean = float(np.mean([0.5 * (words[i]["y1"] + words[i]["y2"]) for i in cl]))
        lam = 0.92 if y_mean > 0.58 * float(h) else 0.88
        for i in cl:
            words[i]["wt"] = max(words[i]["wt"], lam * mx_w)


def _merge_phone_spans(words: list[dict[str, Any]], w: int) -> list[dict[str, Any]]:
    """Склейка соседних токенов в одной визуальной строке по X, если вместе похоже на телефон RU."""
    if not words:
        return words
    gap_tol = max(6, int(0.018 * float(w)))
    by_row: dict[int, list[int]] = {}
    for i, wd in enumerate(words):
        rid = int(wd.get("vrow", i))
        by_row.setdefault(rid, []).append(i)
    used = [False] * len(words)
    out: list[dict[str, Any]] = []

    def _gap_ok(chain: list[int], nxt: int) -> bool:
        return words[nxt]["x1"] - words[chain[-1]]["x2"] <= gap_tol

    for _rid, idxs in sorted(by_row.items(), key=lambda x: x[0]):
        idxs = sorted(idxs, key=lambda i: words[i]["x1"])
        k = 0
        while k < len(idxs):
            ii = idxs[k]
            if used[ii]:
                k += 1
                continue
            best_chain: list[int] | None = None
            for end in range(k + 1, min(k + 10, len(idxs)) + 1):
                chain = idxs[k:end]
                if any(used[j] for j in chain):
                    break
                bad = False
                for t in range(1, len(chain)):
                    if not _gap_ok(chain[:t], chain[t]):
                        bad = True
                        break
                if bad:
                    break
                merged_txt = "".join(words[j]["txt"] for j in chain)
                d = _digits_only(merged_txt)
                if len(d) >= 11 and (d.startswith("7") or d.startswith("8")):
                    best_chain = list(chain)
            if best_chain:
                x1 = min(words[j]["x1"] for j in best_chain)
                y1 = min(words[j]["y1"] for j in best_chain)
                x2 = max(words[j]["x2"] for j in best_chain)
                y2 = max(words[j]["y2"] for j in best_chain)
                wt = max(words[j]["wt"] for j in best_chain) + 0.12
                lk = words[best_chain[0]]["line_key"]
                txt = "".join(words[j]["txt"] for j in best_chain)
                out.append({"x1": x1, "y1": y1, "x2": x2, "y2": y2, "wt": float(wt), "line_key": lk, "txt": txt})
                for j in best_chain:
                    used[j] = True
                k += len(best_chain)
            else:
                out.append({**words[ii], "txt": words[ii].get("txt", "")})
                used[ii] = True
                k += 1

    for i, wd in enumerate(words):
        if not used[i]:
            out.append({**wd, "txt": wd.get("txt", "")})
    return out


def _assign_visual_row_ids(words: list[dict[str, Any]], h: int) -> None:
    yc = np.array([0.5 * (w["y1"] + w["y2"]) for w in words], dtype=np.float64)
    tol = max(4.0, 0.014 * float(h))
    clusters: list[list[int]] = []
    for idx in np.argsort(yc):
        yv = float(yc[int(idx)])
        for cl in clusters:
            my = float(np.mean(yc[cl]))
            if abs(yv - my) <= tol:
                cl.append(int(idx))
                break
        else:
            clusters.append([int(idx)])
    vrow = [0] * len(words)
    for ri, cl in enumerate(clusters):
        for i in cl:
            vrow[i] = ri
    for i, wd in enumerate(words):
        wd["vrow"] = vrow[i]


def _stamp_saliency_from_raster(
    raster_path: Path, out_h: int, out_w: int
) -> tuple[np.ndarray | None, dict[str, Any]]:
    """
    Печать по растру: красные/оранжевые и синие насыщенные пятна в ROI (низ / правый нижний угол).
    Синий канал только в углу, чтобы реже цеплять синий логотип в шапке.
    """
    meta: dict[str, Any] = {"stamp_red": False, "stamp_blue": False}
    if not raster_path.is_file():
        return None, meta
    try:
        rgb = np.asarray(Image.open(raster_path).convert("RGB"), dtype=np.uint8)
        h0, w0 = rgb.shape[:2]
        hsv = cv2.cvtColor(rgb, cv2.COLOR_RGB2HSV)

        roi_wide = np.zeros((h0, w0), dtype=np.uint8)
        roi_wide[int(0.58 * h0) :, :] = 255
        rc = np.zeros((h0, w0), dtype=np.uint8)
        rc[int(0.48 * h0) :, int(0.52 * w0) :] = 255
        roi_wide = cv2.bitwise_or(roi_wide, rc)

        exclude_top = np.ones((h0, w0), dtype=np.uint8) * 255
        exclude_top[: int(0.22 * h0), :] = 0

        roi_corner = np.zeros((h0, w0), dtype=np.uint8)
        roi_corner[int(0.40 * h0) :, int(0.46 * w0) :] = 255
        roi_blue_wide = np.zeros((h0, w0), dtype=np.uint8)
        roi_blue_wide[int(0.45 * h0) :, :] = 255
        roi_blue = cv2.bitwise_or(roi_corner, roi_blue_wide)
        roi_blue = cv2.bitwise_and(roi_blue, exclude_top)

        m1 = cv2.inRange(hsv, np.array([0, 45, 45]), np.array([12, 255, 255]))
        m2 = cv2.inRange(hsv, np.array([168, 45, 45]), np.array([180, 255, 255]))
        red_raw = cv2.bitwise_or(m1, m2)
        red_masked = cv2.bitwise_and(red_raw, roi_wide)
        meta["stamp_red"] = bool(float(np.max(red_masked)) >= 16.0)

        blue_raw = cv2.inRange(hsv, np.array([98, 52, 42]), np.array([132, 255, 255]))
        blue_masked = cv2.bitwise_and(blue_raw, roi_blue)
        meta["stamp_blue"] = bool(float(np.max(blue_masked)) >= 16.0)

        mask = cv2.bitwise_or(red_masked, blue_masked)
        if float(np.mean(mask)) < 0.00045:
            return None, meta
        k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (9, 9))
        mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, k)
        k2 = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (15, 15))
        mask = cv2.dilate(mask, k2, iterations=1)
        sal = mask.astype(np.float32) / 255.0
        sal = cv2.GaussianBlur(sal, (0, 0), sigmaX=2.8)
        mx = float(np.max(sal))
        if mx < 0.028:
            return None, meta
        sal = sal / mx
        if (w0, h0) != (out_w, out_h):
            sal = cv2.resize(sal, (out_w, out_h), interpolation=cv2.INTER_AREA)
        return sal, meta
    except Exception:
        return None, meta


def build_semantic_saliency_map(
    parsed: dict[str, Any],
    raster_w: int,
    raster_h: int,
    raster_path: Path | None = None,
    *,
    enable_roi_fusion: bool = False,
    roi_fusion_boost: Any | None = None,
) -> tuple[np.ndarray | None, dict[str, Any]]:
    """
    Салентность raster_h × raster_w и словарь статистики/флагов для explainability.
    """
    stats: dict[str, Any] = {
        "stamp_layer": False,
        "stamp_red": False,
        "stamp_blue": False,
        "p95": None,
        "sal_max": None,
    }
    w, h = int(raster_w), int(raster_h)
    if w < 8 or h < 8:
        return None, stats

    pages = ((parsed.get("image_data") or {}).get("pages") or []) if isinstance(parsed, dict) else []
    if not pages:
        return None, stats

    page0 = next((p for p in pages if int(p.get("page_number") or 1) == 1), pages[0])
    o = page0.get("ocr_data") or {}
    if not isinstance(o, dict):
        o = {}

    text = o.get("text") or []
    conf = o.get("conf") or []
    left = o.get("left") or []
    top = o.get("top") or []
    width = o.get("width") or []
    height = o.get("height") or []

    n = min(len(left), len(top), len(width), len(height), len(conf), len(text))
    if n == 0:
        sal = np.zeros((h, w), dtype=np.float32)
        if raster_path is not None:
            stamp, stamp_meta = _stamp_saliency_from_raster(Path(raster_path), h, w)
            stats["stamp_red"] = bool(stamp_meta.get("stamp_red"))
            stats["stamp_blue"] = bool(stamp_meta.get("stamp_blue"))
            if stamp is not None:
                sal = np.maximum(sal, 0.82 * stamp)
                stats["stamp_layer"] = True
        if float(np.max(sal)) <= 1e-9:
            return None, stats
        sal = np.clip(sal, 0.0, None)
        stats["sal_max"] = round(float(np.max(sal)), 6)
        pos = sal[sal > 1e-9]
        if pos.size > 0:
            pnorm = float(np.percentile(pos, _SALIENCY_NORM_PERCENTILE))
            stats["p95"] = round(pnorm, 6)
            stats["sal_norm_percentile"] = int(_SALIENCY_NORM_PERCENTILE)
            if pnorm > 1e-9:
                sal = np.clip(sal / pnorm, 0.0, 1.0)
        u8_pre = (np.clip(sal, 0.0, 1.0) * 255.0).astype(np.uint8)
        try:
            clahe = cv2.createCLAHE(clipLimit=2.2, tileGridSize=(8, 8))
            u8_pre = clahe.apply(u8_pre)
        except Exception:
            pass
        sal = u8_pre.astype(np.float32) / 255.0
        blur_narrow = float(max(1.0, min(3.5, 0.007 * float(min(h, w)))))
        blur_wide = float(max(2.0, min(7.5, 0.014 * float(min(h, w)))))
        sal_u8 = (np.clip(sal, 0.0, 1.0) * 255.0).astype(np.uint8)
        narrow = np.asarray(
            Image.fromarray(sal_u8).filter(ImageFilter.GaussianBlur(radius=blur_narrow)),
            dtype=np.float32,
        ) / 255.0
        wide = np.asarray(
            Image.fromarray(sal_u8).filter(ImageFilter.GaussianBlur(radius=blur_wide)),
            dtype=np.float32,
        ) / 255.0
        sal = np.maximum(narrow, 0.48 * wide)
        mx = float(np.max(sal))
        if mx > 1e-9:
            sal = sal / mx
        stats["sal_max_after"] = round(mx, 6)
        return sal, stats

    size = page0.get("image_size")
    ocr_w = ocr_h = None
    if isinstance(size, (list, tuple)) and len(size) >= 2:
        try:
            ocr_w, ocr_h = float(size[0]), float(size[1])
        except (TypeError, ValueError):
            ocr_w = ocr_h = None
    if ocr_w is None or ocr_h is None or ocr_w < 8 or ocr_h < 8:
        max_x, max_y = 1.0, 1.0
        for i in range(n):
            try:
                max_x = max(max_x, float(left[i]) + float(width[i]))
                max_y = max(max_y, float(top[i]) + float(height[i]))
            except (TypeError, ValueError, IndexError):
                continue
        sx = float(w) / max_x
        sy = float(h) / max_y
    else:
        sx = float(w) / ocr_w
        sy = float(h) / ocr_h

    anchors = _collect_parsed_anchors(parsed)
    words: list[dict[str, Any]] = []
    noise_line_keys = _ocr_debug_overlay_line_keys(o) | _ocr_gapset_target_line_keys(o)

    for i in range(n):
        t = str(text[i] or "").strip()
        if not t:
            continue
        if _line_key(o, i) in noise_line_keys:
            continue
        if _is_overlay_noise_token(t) or _is_gapset_target_noise_token(t):
            continue
        try:
            c_raw = float(conf[i])
        except (TypeError, ValueError):
            c_raw = 0.0
        if c_raw < 0:
            continue
        if c_raw == 0 and not _token_has_letter(t):
            continue
        try:
            x1 = int(max(0, min(w - 1, round(float(left[i]) * sx))))
            y1 = int(max(0, min(h - 1, round(float(top[i]) * sy))))
            x2 = int(max(x1 + 1, min(w, round((float(left[i]) + float(width[i])) * sx))))
            y2 = int(max(y1 + 1, min(h, round((float(top[i]) + float(height[i])) * sy))))
        except (TypeError, ValueError, IndexError):
            continue
        area = max(1, (x2 - x1) * (y2 - y1))
        y_mid_px = 0.5 * float(y1 + y2)
        frac_y = y_mid_px / float(h) if h else 0.0
        if c_raw <= 28 and area > (0.12 * w * h) and frac_y < 0.65:
            continue

        c_eff = _TESS_CONF_FLOOR if c_raw == 0 else c_raw
        wt = _word_weight(t, c_eff, anchors)
        words.append(
            {
                "x1": x1,
                "y1": y1,
                "x2": x2,
                "y2": y2,
                "wt": float(wt),
                "line_key": _line_key(o, i),
                "txt": t,
            }
        )

    sal = np.zeros((h, w), dtype=np.float32)
    if words:
        _propagate_tesseract_lines(words, o)
        _assign_visual_row_ids(words, h)
        words = _merge_phone_spans(words, w)
        _assign_visual_row_ids(words, h)
        _propagate_visual_rows(words, h)
        for wd in words:
            x1, y1, x2, y2, wt = wd["x1"], wd["y1"], wd["x2"], wd["y2"], wd["wt"]
            sal[y1:y2, x1:x2] = np.maximum(sal[y1:y2, x1:x2], wt)

    if raster_path is not None:
        stamp, stamp_meta = _stamp_saliency_from_raster(Path(raster_path), h, w)
        stats["stamp_red"] = bool(stamp_meta.get("stamp_red"))
        stats["stamp_blue"] = bool(stamp_meta.get("stamp_blue"))
        if stamp is not None:
            sal = np.maximum(sal, 0.82 * stamp)
            stats["stamp_layer"] = True

    # Полосы-заглушки только если нет ни слов, ни штампа — иначе дают горизонтальные «щели» на overlay.
    if float(np.max(sal)) <= 0 and not stats.get("stamp_layer"):
        stripe_h = max(2, h // 90)
        for y in range(int(h * 0.15), int(h * 0.9), max(10, h // 32)):
            sal[y : min(h, y + stripe_h), int(w * 0.08) : int(w * 0.92)] = np.maximum(
                sal[y : min(h, y + stripe_h), int(w * 0.08) : int(w * 0.92)], 0.1
            )
        stats["stripe_fallback_used"] = True

    if float(np.max(sal)) <= 0:
        return None, stats

    sal = np.clip(sal, 0.0, None)
    stats["sal_max"] = round(float(np.max(sal)), 6)
    pos = sal[sal > 1e-9]
    if pos.size > 0:
        pnorm = float(np.percentile(pos, _SALIENCY_NORM_PERCENTILE))
        stats["p95"] = round(pnorm, 6)
        stats["sal_norm_percentile"] = int(_SALIENCY_NORM_PERCENTILE)
        if pnorm > 1e-9:
            sal = np.clip(sal / pnorm, 0.0, 1.0)

    u8_pre = (np.clip(sal, 0.0, 1.0) * 255.0).astype(np.uint8)
    try:
        clahe = cv2.createCLAHE(clipLimit=2.2, tileGridSize=(8, 8))
        u8_pre = clahe.apply(u8_pre)
    except Exception:
        pass
    sal = u8_pre.astype(np.float32) / 255.0

    blur_narrow = float(max(1.0, min(3.5, 0.007 * float(min(h, w)))))
    blur_wide = float(max(2.0, min(7.5, 0.014 * float(min(h, w)))))
    sal_u8 = (np.clip(sal, 0.0, 1.0) * 255.0).astype(np.uint8)
    narrow = np.asarray(
        Image.fromarray(sal_u8).filter(ImageFilter.GaussianBlur(radius=blur_narrow)),
        dtype=np.float32,
    ) / 255.0
    wide = np.asarray(
        Image.fromarray(sal_u8).filter(ImageFilter.GaussianBlur(radius=blur_wide)),
        dtype=np.float32,
    ) / 255.0
    sal = np.maximum(narrow, 0.48 * wide)
    mx = float(np.max(sal))
    if mx > 1e-9:
        sal = sal / mx
    stats["sal_max_after"] = round(mx, 6)

    if enable_roi_fusion and roi_fusion_boost is not None:
        boost = np.asarray(roi_fusion_boost, dtype=np.float32)
        if boost.ndim == 2 and boost.shape == sal.shape:
            stats["roi_fusion_applied"] = True
            sal = np.clip(sal + 0.35 * np.clip(boost, 0.0, 1.0), 0.0, 1.0)
            mx2 = float(np.max(sal))
            if mx2 > 1e-9:
                sal = sal / mx2
        else:
            stats["roi_fusion_skipped"] = "shape_mismatch"
    else:
        stats["roi_fusion_applied"] = False

    return sal, stats
