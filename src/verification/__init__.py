"""Единая система проверки чека (парсинг + визуал + метаданные + дубликаты + вердикты)."""

from src.verification.pipeline import CheckVerificationPipeline, run_verification_for_document
from src.verification.verdict_registry import VerdictCode, derive_authenticity_from_verdicts

__all__ = [
    "CheckVerificationPipeline",
    "run_verification_for_document",
    "VerdictCode",
    "derive_authenticity_from_verdicts",
]
