"""Загрузка PDF для обучения vision из каталогов «оригинал» / «фейк»."""
from __future__ import annotations

import logging
from pathlib import Path
from typing import Sequence

logger = logging.getLogger(__name__)


def _iter_pdf_files(root: Path) -> list[Path]:
    if not root.is_dir():
        return []
    paths: list[Path] = []
    for p in root.rglob("*"):
        if p.is_file() and p.suffix.lower() == ".pdf":
            paths.append(p.resolve())
    return sorted(paths, key=lambda x: str(x))


def _dedupe_paths(paths: Sequence[Path]) -> list[Path]:
    seen: set[tuple[str, int]] = set()
    out: list[Path] = []
    for p in paths:
        try:
            st = p.stat()
            key = (p.name, st.st_size)
        except OSError:
            out.append(p)
            continue
        if key in seen:
            continue
        seen.add(key)
        out.append(p)
    return out


def _quick_pdf_ok(path: Path) -> bool:
    try:
        import fitz

        doc = fitz.open(path)
        ok = len(doc) > 0
        doc.close()
        return ok
    except Exception as e:
        logger.debug("Skip bad PDF %s: %s", path, e)
        return False


def load_folder_training_data(
    original_dir: str | Path,
    fake_dir: str | Path,
    *,
    min_examples: int = 10,
    validate_pdf: bool = True,
    dedupe_by_name_size: bool = True,
) -> tuple[list[str], list[float], list[None]] | None:
    """
    Собирает пути и метки: оригинал = 1.0, фейк = 0.0.

    Returns:
        (pdf_paths_str, labels, anomaly_labels_all_None) или None если мало примеров.
    """
    orig_root = Path(original_dir).expanduser().resolve()
    fake_root = Path(fake_dir).expanduser().resolve()

    orig_paths = _iter_pdf_files(orig_root)
    fake_paths = _iter_pdf_files(fake_root)

    if validate_pdf:
        orig_paths = [p for p in orig_paths if _quick_pdf_ok(p)]
        fake_paths = [p for p in fake_paths if _quick_pdf_ok(p)]

    if dedupe_by_name_size:
        orig_paths = _dedupe_paths(orig_paths)
        fake_paths = _dedupe_paths(fake_paths)

    pdf_paths: list[str] = []
    labels: list[float] = []

    for p in orig_paths:
        pdf_paths.append(str(p))
        labels.append(1.0)
    for p in fake_paths:
        pdf_paths.append(str(p))
        labels.append(0.0)

    n = len(pdf_paths)
    if n < min_examples:
        logger.warning("Недостаточно PDF в папках: %s < %s (оригинал=%s, фейк=%s)", n, min_examples, len(orig_paths), len(fake_paths))
        return None

    logger.info(
        "Папки: оригинал=%s файлов, фейк=%s файлов, всего=%s",
        len(orig_paths),
        len(fake_paths),
        n,
    )
    anomaly_labels: list[None] = [None] * n
    return pdf_paths, labels, anomaly_labels
