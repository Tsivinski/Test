from src.models.enums import AuthenticityStatus
from src.services.telegram_document_persist import _ensure_min_verdicts_for_non_authentic


def test_non_authentic_gets_default_verdict_when_empty() -> None:
    suspicious = _ensure_min_verdicts_for_non_authentic([], AuthenticityStatus.SUSPICIOUS.value)
    fake = _ensure_min_verdicts_for_non_authentic([], AuthenticityStatus.FAKE.value)

    assert suspicious == ["ML_HIGH_FAKE_RISK"]
    assert fake == ["FAKE_PROOF"]


def test_authentic_can_stay_without_verdicts() -> None:
    authentic = _ensure_min_verdicts_for_non_authentic([], AuthenticityStatus.AUTHENTIC.value)
    assert authentic == []
