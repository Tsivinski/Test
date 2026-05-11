"""Тесты загрузки обучающих папок vision."""
from __future__ import annotations

from pathlib import Path

from src.ml.vision.folder_dataset import load_folder_training_data


def test_load_folder_insufficient(tmp_path: Path) -> None:
    orig = tmp_path / "Оригинал"
    fake = tmp_path / "Фейк"
    orig.mkdir()
    fake.mkdir()
    assert load_folder_training_data(orig, fake, min_examples=1) is None


def test_load_folder_skips_non_pdf(tmp_path: Path) -> None:
    orig = tmp_path / "o"
    fake = tmp_path / "f"
    orig.mkdir()
    fake.mkdir()
    (orig / "readme.txt").write_text("x")
    assert load_folder_training_data(orig, fake, min_examples=1, validate_pdf=False) is None
