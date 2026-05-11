"""
Refined Verdict Types for Accurate Fraud Detection
Only 25 essential verdicts that truly indicate fraud or serious issues
"""

# Веса вердиктов для расчета rules_risk
VERDICT_WEIGHTS = {
    "CRITICAL": 5.0,
    "HIGH_RISK": 3.0,
    "MEDIUM_RISK": 1.5,
    "LOW": 0.5  # для будущих расширений
}

# Hard critical вердикты - автоматически приводят к статусу "Поддельный"
HARD_CRITICAL_VERDICTS = [
    "DATE_MODIFIED_BEFORE_CREATED",
    "FUTURE_DATE_METADATA",
    "TEXT_OVERLAY_DETECTED",
    "SIGNATURE_ANOMALY",
    "INVALID_PDF_STRUCTURE"
]

VERDICT_CATEGORIES = {
    "CRITICAL": {
        # PDF Metadata Anomalies (truly fraudulent)
        "DATE_MODIFIED_BEFORE_CREATED": "Дата модификации раньше даты создания",
        "FUTURE_DATE_METADATA": "Будущая дата в метаданных PDF",
        "FUTURE_DATE_OPERATION": "Будущая дата операции",
        "METADATA_TAMPERING": "Признаки изменения метаданных",
        # Content Integrity (truly fraudulent)
        "TEXT_OVERLAY_DETECTED": "Обнаружено наложение текста",
        "MULTIPLE_CREATION_DATES": "Несколько дат создания в метаданных",
        "SIGNATURE_ANOMALY": "Аномалии цифровой подписи",
        "INVALID_PDF_STRUCTURE": "Нарушена структура PDF документа",
    },
    "HIGH_RISK": {
        # Banking Data Issues (important)
        "LOW_BANK_CONFIDENCE": "Очень низкая уверенность в определении банка ({confidence}%)",
        "BANK_FORMAT_MISMATCH": "Несоответствие банка и формата чека",
        "INVALID_TRANSACTION_CODE": "Неверный код операции",
        "SUSPICIOUS_ACCOUNT_NUMBER": "Подозрительный номер счета",
        "MISSING_SECURITY_ELEMENTS": "Отсутствуют элементы защиты",
        # Content Quality (important)
        "VERY_LOW_OCR_CONFIDENCE": "Очень низкое качество распознавания текста ({confidence}%)",
        "IMAGE_QUALITY_VERY_LOW": "Очень низкое качество изображения",
        "FONT_INCONSISTENCY": "Несогласованность шрифтов",
        "COLOR_SCHEME_ANOMALY": "Аномалии в цветовой схеме",
        "LAYOUT_INCONSISTENCY": "Серьезное нарушение стандартной компоновки",
    },
    "MEDIUM_RISK": {
        # Missing Critical Data (only critical fields)
        "MISSING_AMOUNT": "Не удалось извлечь сумму операции",
        "MISSING_DATE": "Не удалось извлечь дату операции",
        "MISSING_STATUS": "Не удалось извлечь статус операции",
        "UNKNOWN_BANK": "Банк не определен",
        # Temporal Anomalies (only important ones)
        "TIME_MISMATCH": "Серьезное несоответствие времени создания и операции",
        "NO_METADATA": "Полностью отсутствуют метаданные PDF",
    },
}


def get_verdict_message(category: str, verdict_type: str, **kwargs) -> str:
    """Get formatted verdict message with parameters"""
    if category not in VERDICT_CATEGORIES:
        return f"Неизвестная категория: {category}"

    if verdict_type not in VERDICT_CATEGORIES[category]:
        return f"Неизвестный тип вердикта: {verdict_type}"

    template = VERDICT_CATEGORIES[category][verdict_type]
    return template.format(**kwargs)


def get_all_verdict_types() -> dict:
    """Get all verdict types organized by category"""
    return VERDICT_CATEGORIES


def get_verdicts_by_risk_level(risk_level: str) -> list:
    """Get all verdicts for a specific risk level"""
    if risk_level not in VERDICT_CATEGORIES:
        return []

    return list(VERDICT_CATEGORIES[risk_level].keys())


def get_verdict_weight(category: str) -> float:
    """
    Получить вес вердикта по категории
    
    Args:
        category: Категория вердикта (CRITICAL, HIGH_RISK, MEDIUM_RISK, LOW)
    
    Returns:
        Вес вердикта (float)
    """
    return VERDICT_WEIGHTS.get(category, 0.5)


def is_hard_critical(verdict_type: str) -> bool:
    """
    Проверить, является ли вердикт hard critical
    
    Args:
        verdict_type: Тип вердикта (например, "DATE_MODIFIED_BEFORE_CREATED")
    
    Returns:
        True если вердикт является hard critical
    """
    return verdict_type in HARD_CRITICAL_VERDICTS


def get_verdict_category_from_message(verdict_message: str) -> str:
    """
    Определить категорию вердикта по его сообщению
    
    Args:
        verdict_message: Текст вердикта
    
    Returns:
        Категория вердикта или None если не найдена
    """
    # Ищем вердикт в каждой категории
    for category, verdicts in VERDICT_CATEGORIES.items():
        for verdict_type, message_template in verdicts.items():
            # Проверяем, содержит ли сообщение ключевые слова из шаблона
            # Убираем параметры из шаблона для сравнения
            template_clean = message_template.split('{')[0].strip()
            if template_clean in verdict_message or verdict_message.startswith(template_clean):
                return category
    return None
