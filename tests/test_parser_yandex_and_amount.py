from src.parsers.advanced_parser import AdvancedCheckParser


def test_extract_bank_detects_yandex_bank_aliases() -> None:
    parser = AdvancedCheckParser()
    text = """
    Квитанция
    Получатель: Yandex Bank
    Сервис: YooMoney
    """
    assert parser._extract_bank(text) == "Яндекс Банк"


def test_extract_amount_prefers_contextual_value() -> None:
    parser = AdvancedCheckParser()
    text = """
    Комиссия 999,99 ₽
    К списанию: 22,04 ₽
    Доп. сумма 1234,56 ₽
    """
    assert parser._extract_amount(text) == 22.04


def test_extract_amount_prefers_summa_operacii_over_generic_fields() -> None:
    parser = AdvancedCheckParser()
    text = """
    Сумма: 500,00 ₽
    Сумма операции: 450,00 ₽
    """
    assert parser._extract_amount(text) == 450.00


def test_extract_amount_ignores_negative_context_values() -> None:
    parser = AdvancedCheckParser()
    text = """
    Комиссия: 99,00 ₽
    Кэшбэк: 10,00 ₽
    Остаток: 10 000,00 ₽
    К списанию: 900,00 ₽
    """
    assert parser._extract_amount(text) == 900.00
