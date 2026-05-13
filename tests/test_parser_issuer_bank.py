"""Банк эмитента: приоритет блока отправителя над банком получателя в полном тексте."""

from __future__ import annotations

from src.parsers.advanced_parser import AdvancedCheckParser


def test_issuer_window_prefers_ozon_over_recipient_tbank() -> None:
    p = AdvancedCheckParser()
    text = (
        "Исходящий перевод СБП\n"
        "Банк отправителя: Ozon банк\n"
        "Сумма 2000 ₽\n"
        "---\n"
        "Банк получателя: Т-Банк\n"
        "Получатель: Иван И.\n"
    )
    window = p._issuer_text_for_bank_detection(text)
    assert "ozon" in window.lower() or "озон" in window.lower()
    assert p._extract_bank(window, treat_sbp_as_sber=False) == "Ozon"
    # Во всём тексте «СБП» по-прежнему может трактоваться как Сбер (legacy), зато эмитент — из окна.
    assert p._extract_bank(text) == "Сбербанк"


def test_issuer_window_ozon_over_fb_tbank_email() -> None:
    """E-mail Т-Банка у получателя не должен перебивать Ozon в блоке отправителя."""
    p = AdvancedCheckParser()
    text = (
        "Исходящий перевод СБП\n"
        "Банк отправителя: Ozon банк\n"
        "Получатель: fb@tbank.ru\n"
        "Банк получателя: Т-Банк\n"
    )
    window = p._issuer_text_for_bank_detection(text)
    assert p._extract_bank(window, treat_sbp_as_sber=False) == "Ozon"


def test_issuer_detection_used_in_parse_flow_order() -> None:
    """Полный текст даёт Т-Банк; окно отправителя — Ozon (как в реальном СБП)."""
    p = AdvancedCheckParser()
    text = (
        "Перевод\n"
        "Банк отправителя: озон банк\n"
        "Дата 01.01.2026\n"
        "Банк получателя: Т-Банк\n"
    )
    issuer = p._issuer_text_for_bank_detection(text)
    assert p._extract_bank(issuer, treat_sbp_as_sber=False) == "Ozon"
