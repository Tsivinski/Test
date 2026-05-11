"""Перцептивный хеш первой страницы (dHash) для поиска дубликатов при разном file_hash."""
from __future__ import annotations

import re
from pathlib import Path

import numpy as np
from PIL import Image

PHASH_PREFIX = "dh1"
# Порог Хэмминга: один и тот же чек, пересохранённый в другой PDF, обычно близок; разные чеки — дальше.
DEFAULT_PHASH_MAX_HAMMING = 12

_HASH_RE = re.compile(r"^dh1:([0-9a-f]{16})$", re.I)


def compute_dhash_from_path(image_path: Path) -> str | None:
    """64-битный dHash; возвращает строку вида dh1:<16 hex> или None при ошибке."""
    try:
        img = Image.open(image_path).convert("L")
        img = img.resize((9, 8), Image.Resampling.LANCZOS)
        pixels = np.asarray(img, dtype=np.int16)
        bits: list[int] = []
        for row in range(8):
            for col in range(8):
                bits.append(1 if pixels[row, col] > pixels[row, col + 1] else 0)
        value = 0
        for b in bits:
            value = (value << 1) | b
        return f"{PHASH_PREFIX}:{value:016x}"
    except Exception:
        return None


def _parse_phash(h: str | None) -> int | None:
    if not h:
        return None
    m = _HASH_RE.match(h.strip())
    if not m:
        return None
    return int(m.group(1), 16)


def phash_hamming_distance(a: str | None, b: str | None) -> int | None:
    """Расстояние Хэмминга между двумя dh1-хешами; None если сравнить нельзя."""
    va, vb = _parse_phash(a), _parse_phash(b)
    if va is None or vb is None:
        return None
    return (va ^ vb).bit_count()
