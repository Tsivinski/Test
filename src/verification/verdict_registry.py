"""Канонические коды вердиктов и производные статусы подлинности."""
from __future__ import annotations

import os
from enum import Enum
from typing import Any, FrozenSet


class VerdictSeverity(str, Enum):
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class VerdictCode(str, Enum):
    """Коды в духе внешней спецификации; пустой список вердиктов = документ достоверен."""

    PROOF_EXISTS = "PROOF_EXISTS"
    INCORRECT = "INCORRECT"
    WRONG_STATUS = "WRONG_STATUS"
    DATE_NOT_MATCH = "DATE_NOT_MATCH"
    UNKNOWN_FILE = "UNKNOWN_FILE"
    UNKNOWN_PRODUCER = "UNKNOWN_PRODUCER"
    WRONG_BYTES = "WRONG_BYTES"
    FAKE_PROOF = "FAKE_PROOF"
    # Подтипы FAKE_PROOF (отдельные коды для API)
    FAKE_PROOF_WRONG_METADATA = "FAKE_PROOF_WRONG_METADATA"
    FAKE_PROOF_MODIFIED = "FAKE_PROOF_MODIFIED"
    FAKE_PROOF_FONTS_NOT_MATCH = "FAKE_PROOF_FONTS_NOT_MATCH"
    FAKE_PROOF_WRONG_LOGO_POSITION = "FAKE_PROOF_WRONG_LOGO_POSITION"
    ML_HIGH_FAKE_RISK = "ML_HIGH_FAKE_RISK"


# Наиболее значимые по спецификации
HIGH_IMPACT_VERDICTS: FrozenSet[str] = frozenset(
    {
        VerdictCode.FAKE_PROOF.value,
        VerdictCode.FAKE_PROOF_WRONG_METADATA.value,
        VerdictCode.FAKE_PROOF_MODIFIED.value,
        VerdictCode.FAKE_PROOF_FONTS_NOT_MATCH.value,
        VerdictCode.FAKE_PROOF_WRONG_LOGO_POSITION.value,
        VerdictCode.WRONG_STATUS.value,
        VerdictCode.PROOF_EXISTS.value,
        VerdictCode.INCORRECT.value,
    }
)

VERDICT_MESSAGES_RU: dict[str, str] = {
    VerdictCode.PROOF_EXISTS.value: "Чек с таким же файлом уже загружался",
    VerdictCode.INCORRECT.value: "Файл не похож на банковский чек",
    VerdictCode.WRONG_STATUS.value: "Статус операции не подтверждает успешное выполнение",
    VerdictCode.DATE_NOT_MATCH.value: "Дата или время операции вызывают подозрение",
    VerdictCode.UNKNOWN_FILE.value: "Неизвестный или неподдерживаемый формат файла",
    VerdictCode.UNKNOWN_PRODUCER.value: "PDF создан неизвестным или нетипичным ПО",
    VerdictCode.WRONG_BYTES.value: "Структура файла содержит аномалии",
    VerdictCode.FAKE_PROOF.value: "Обнаружены признаки подделки документа",
    VerdictCode.FAKE_PROOF_WRONG_METADATA.value: "Подделка: аномалии метаданных",
    VerdictCode.FAKE_PROOF_MODIFIED.value: "Подделка: следы изменения содержимого",
    VerdictCode.FAKE_PROOF_FONTS_NOT_MATCH.value: "Подделка: несогласованность шрифтов",
    VerdictCode.FAKE_PROOF_WRONG_LOGO_POSITION.value: "Подделка: сомнительное расположение логотипа",
    VerdictCode.ML_HIGH_FAKE_RISK.value: "Высокий риск подделки по визуальной ML-модели",
}

VERDICT_SEVERITY: dict[str, VerdictSeverity] = {
    VerdictCode.PROOF_EXISTS.value: VerdictSeverity.HIGH,
    VerdictCode.INCORRECT.value: VerdictSeverity.HIGH,
    VerdictCode.WRONG_STATUS.value: VerdictSeverity.HIGH,
    VerdictCode.DATE_NOT_MATCH.value: VerdictSeverity.MEDIUM,
    VerdictCode.UNKNOWN_FILE.value: VerdictSeverity.HIGH,
    VerdictCode.UNKNOWN_PRODUCER.value: VerdictSeverity.MEDIUM,
    VerdictCode.WRONG_BYTES.value: VerdictSeverity.HIGH,
    VerdictCode.FAKE_PROOF.value: VerdictSeverity.CRITICAL,
    VerdictCode.FAKE_PROOF_WRONG_METADATA.value: VerdictSeverity.CRITICAL,
    VerdictCode.FAKE_PROOF_MODIFIED.value: VerdictSeverity.CRITICAL,
    VerdictCode.FAKE_PROOF_FONTS_NOT_MATCH.value: VerdictSeverity.HIGH,
    VerdictCode.FAKE_PROOF_WRONG_LOGO_POSITION.value: VerdictSeverity.HIGH,
    VerdictCode.ML_HIGH_FAKE_RISK.value: VerdictSeverity.MEDIUM,
}

# Маппинг внутренних типов verdict_types_refined → канонические коды (по смыслу)
INTERNAL_VERDICT_PREFIX_TO_CODE: list[tuple[str, str]] = [
    ("DATE_MODIFIED_BEFORE_CREATED", VerdictCode.FAKE_PROOF_WRONG_METADATA.value),
    ("FUTURE_DATE_METADATA", VerdictCode.DATE_NOT_MATCH.value),
    ("FUTURE_DATE_OPERATION", VerdictCode.DATE_NOT_MATCH.value),
    ("METADATA_TAMPERING", VerdictCode.FAKE_PROOF_WRONG_METADATA.value),
    ("TEXT_OVERLAY_DETECTED", VerdictCode.FAKE_PROOF_MODIFIED.value),
    ("INVALID_PDF_STRUCTURE", VerdictCode.WRONG_BYTES.value),
    ("FONT_INCONSISTENCY", VerdictCode.FAKE_PROOF_FONTS_NOT_MATCH.value),
    ("LAYOUT_INCONSISTENCY", VerdictCode.FAKE_PROOF_WRONG_LOGO_POSITION.value),
]


def normalize_legacy_verdict_message(message: str) -> str | None:
    """Если сообщение содержит известный внутренний код — вернуть канонический VerdictCode."""
    if not message:
        return None
    upper = message.upper()
    for prefix, code in INTERNAL_VERDICT_PREFIX_TO_CODE:
        if prefix in upper:
            return code
    # Русские/старые строки из парсера
    low = message.lower()
    if "модификации раньше" in low or (
        "дата" in low and "модификации" in low and "создания" in low
    ):
        return VerdictCode.FAKE_PROOF_WRONG_METADATA.value
    if ("подозрительный producer" in low) or (
        ("producer" in low) and ("подозр" in low)
    ):
        return VerdictCode.UNKNOWN_PRODUCER.value
    if "подозрительные метаданные" in low:
        return VerdictCode.FAKE_PROOF_WRONG_METADATA.value
    if "подозрительное содержимое" in low:
        return VerdictCode.FAKE_PROOF_MODIFIED.value
    return None


def verdict_message_ru(code: str) -> str:
    return VERDICT_MESSAGES_RU.get(code, code)


def derive_authenticity_from_verdicts(verdicts: list[str]) -> tuple[str, float]:
    """
    Пустой verdicts → authentic, высокий score.
    Иначе suspicious или fake по наличию critical/high-impact кодов.
    """
    from src.models.enums import AuthenticityStatus

    if (
        os.environ.get("AUTHENTICITY_SOLE_UNKNOWN_PRODUCER_AS_AUTHENTIC", "")
        .strip()
        .lower()
        in ("1", "true", "yes")
        and verdicts == [VerdictCode.UNKNOWN_PRODUCER.value]
    ):
        return AuthenticityStatus.AUTHENTIC.value, 0.88

    if not verdicts:
        return AuthenticityStatus.AUTHENTIC.value, 0.95

    has_critical = any(VERDICT_SEVERITY.get(v) == VerdictSeverity.CRITICAL for v in verdicts)

    if has_critical or VerdictCode.FAKE_PROOF.value in verdicts:
        return AuthenticityStatus.FAKE.value, max(0.05, 0.35 - 0.05 * len(verdicts))

    return AuthenticityStatus.SUSPICIOUS.value, max(0.25, 0.65 - 0.08 * len(verdicts))


def build_verdicts_payload(
    verdicts: list[str],
    evidence: dict[str, Any],
    parsed: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Контракт для extraction_summary / API: verdicts + evidence + человекочитаемые подписи."""
    from src.verification.verdict_explainability import build_verdicts_detail_rows

    unique = sorted(set(verdicts))
    p = parsed if isinstance(parsed, dict) else {}
    return {
        "verdicts": unique,
        "verdicts_detail": build_verdicts_detail_rows(unique, verdicts, evidence, p),
        "evidence": evidence,
    }
