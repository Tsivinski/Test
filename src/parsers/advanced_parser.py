# advanced_parser.py - Продвинутый парсер чеков с максимальным извлечением данных
import hashlib
import io
import json
import logging
import os
import re
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

import cv2
import fitz  # PyMuPDF
import numpy as np
import pikepdf
import pytesseract
from PIL import Image

logger = logging.getLogger(__name__)

# from banks_manager import get_template_path_for_issuer  # Удален


class AdvancedCheckParser:
    """Продвинутый парсер чеков с максимальным извлечением данных"""

    def __init__(self):
        # Расширенные паттерны для извлечения данных
        self.patterns = {
            # Банки - расширенные паттерны
            "banks": [
                r"(?i)(сбербанк|sberbank|сбп|sber)",
                r"(?i)(т-?банк|tinkoff|t-bank|тинькофф)",
                r"(?i)(альфа-?банк|alfabank|альфа)",
                r"(?i)(втб|vtb|вбрр)",
                r"(?i)(псб|psb|промсвязьбанк)",
                r"(?i)(райффайзен|raiffeisen|райффайзенбанк)",
                r"(?i)(открытие|openbank|банк открытие)",
                r"(?i)(россельхозбанк|rshb|рсхб)",
                r"(?i)(газпромбанк|gazprombank|гпб)",
                r"(?i)(мкб|moscow_credit_bank|московский кредитный банк)",
                r"(?i)(уралсиб|uralsib)",
                r"(?i)(росбанк|rosbank)",
                r"(?i)(юникредит|unicredit)",
                r"(?i)(акбарс|akbars)",
                r"(?i)(татфондбанк|tatfondbank)",
            ],
            # Суммы
            "amounts": [
                r"(?i)(сумма|amount|total|итого)[\s:]*(\d+[.,]\d{2})",
                r"(\d+[.,]\d{2})\s*(?:₽|руб|рублей|rub)",
                r"(\d+[.,]\d{2})\s*(?:i|I)",  # Т-Банк использует i вместо ₽
                r"(\d+[.,]\d{2})\s*(?:р\.|р)",
                r"(\d+[.,]\d{2})\s*₽",  # Простой паттерн для ₽
                r"(\d+[.,]\d{2})",  # Любое число с запятой/точкой
            ],
            # Даты и время
            "dates": [
                r"(\d{1,2}[./]\d{1,2}[./]\d{2,4})",
                r"(\d{1,2}\s+(?:января|февраля|марта|апреля|мая|июня|июля|августа|сентября|октября|ноября|декабря)\s+\d{4})",
                r"(\d{4}-\d{2}-\d{2})",
            ],
            "times": [
                r"(\d{1,2}:\d{2}(?::\d{2})?)",
                r"(\d{1,2}\.\d{2}(?:\.\d{2})?)",
            ],
            # Номера карт
            "cards": [
                r"(\d{4}\s*\d{4}\s*\d{4}\s*\d{4})",
                r"(\*\*\*\*\s*\*\*\*\*\s*\*\*\*\*\s*\d{4})",
            ],
            # Номера чеков
            "receipts": [
                r"(?i)(чек|receipt|документ)[\s№#:]*(\d+)",
                r"№\s*(\d+)",
                r"#\s*(\d+)",
            ],
            # Статусы операций
            "statuses": [
                r"(?i)(успешно|success|выполнено|completed)",
                r"(?i)(отклонено|declined|отказ|rejected)",
                r"(?i)(в обработке|processing|pending)",
                r"(?i)(ошибка|error|failed)",
            ],
            # Мерчанты
            "merchants": [
                r"(?i)(магазин|store|shop|торговая точка)[\s:]*([^\\n]+)",
                r"(?i)(продавец|seller|merchant)[\s:]*([^\\n]+)",
                r"(?i)(получатель|recipient)[\s:]*([^\\n]+)",
            ],
            # Категории
            "categories": [
                r"(?i)(продукты|food|grocery)",
                r"(?i)(транспорт|transport|taxi|metro)",
                r"(?i)(кафе|ресторан|cafe|restaurant)",
                r"(?i)(аптека|pharmacy|drugstore)",
                r"(?i)(топливо|fuel|gas|бензин)",
                r"(?i)(интернет|internet|online)",
                r"(?i)(развлечения|entertainment)",
            ],
        }

        # Эталонные producer по банкам
        # Включает как специфичные для банков, так и общие доверенные producers
        self.producer_map = {
            "Сбербанк": [
                "Sberbank PDF Engine", "Sberbank", "Sberbank Mobile", 
                "Sberbank Online", "Sberbank App", "Сбербанк"
            ],
            "Т-Банк": [
                "Tinkoff", "T-Bank PDF Engine", "Tinkoff Bank",
                "Tinkoff Mobile", "Tinkoff App", "Т-Банк", "Тинькофф"
            ],
            "Альфабанк": [
                "Alfa PDF Engine", "Alfa Bank", "AlfaBank",
                "Alfa Mobile", "Alfa App", "Альфабанк", "Альфа-Банк"
            ],
            "ВТБ": [
                "VTB PDF Engine", "VTB Bank", "VTB",
                "VTB Online", "VTB Mobile", "ВТБ"
            ],
            "ПСБ": [
                "PSB PDF Engine", "PSB Bank", "Promsvyazbank",
                "PSB Online", "ПСБ", "Промсвязьбанк"
            ],
            "Райффайзен": [
                "Raiffeisen PDF Engine", "Raiffeisen Bank",
                "Raiffeisen Online", "Raiffeisen Mobile", "Райффайзен"
            ],
            "Ozon": [
                "Ozon PDF Engine", "Ozon Bank", "Ozon",
                "Ozon App", "Озон"
            ],
            # Белорусские банки
            "Беларусбанк": [
                "Belarusbank PDF Engine", "Belarusbank", "Беларусбанк",
                "Belarusbank Online", "Belarusbank Mobile", "Беларусбанк Online"
            ],
            "БПС-Сбербанк": [
                "BPS-Sberbank PDF Engine", "BPS-Sberbank", "БПС-Сбербанк",
                "BPS-Sberbank Online", "BPS-Sberbank Mobile", "БПС-Сбербанк Online"
            ],
            "Приорбанк": [
                "Priorbank PDF Engine", "Priorbank", "Приорбанк",
                "Priorbank Online", "Priorbank Mobile", "Приорбанк Online"
            ],
            "Белинвестбанк": [
                "Belinvestbank PDF Engine", "Belinvestbank", "Белинвестбанк",
                "Belinvestbank Online", "Белинвестбанк Online"
            ],
            "МТБанк": [
                "MTBank PDF Engine", "MTBank", "МТБанк",
                "MTBank Online", "МТБанк Online"
            ],
            "Белгазпромбанк": [
                "Belgazprombank PDF Engine", "Belgazprombank", "Белгазпромбанк",
                "Belgazprombank Online", "Белгазпромбанк Online"
            ],
        }
        
        # Общие доверенные producers (используются многими банками и системами)
        # Включает международные, российские и белорусские решения
        self.trusted_producers = [
            # Российские решения (импортозамещение) - широко используются в банках РФ
            "fastreport", "fastreport.net", "fast reports",  # Широко используется в банковском секторе РФ
            "програмбанк", "programbank",  # Российская компания для банковских систем
            "1с", "1c", "1с:предприятие", "1c:enterprise",  # Широко используется в РФ
            "галакс", "galaks",  # Российская банковская система
            "диасофт", "diasoft",  # Российская банковская система
            "рикс", "riks",  # Российская банковская система
            "кворум", "quorum",  # Российская банковская система
            "бис", "bis",  # Банковские информационные системы
            "абс", "abs",  # Автоматизированные банковские системы
            
            # Международные библиотеки, используемые банками РФ и РБ
            "itext", "itextpdf", "itext group", "1t3xt", "itextsharp",
            "oracle", "oracle bi publisher", "bi publisher",
            "jaspersoft", "jasper", "jasperreports",
            "stimulsoft", "stimulsoft reports",  # Используется в РФ
            "crystal reports",
            "quickreport",
            "reportbuilder",
            "rave reports",
            "list & label",
            "microsoft reporting services", "rdl", "rdlc", "ssrs",
            
            # Системные и платформенные генераторы
            "skia", "skia/pdf",
            "adobe", "adobe pdf library", "adobe acrobat", "adobe reader",
            "microsoft", "microsoft word", "microsoft office", "microsoft excel",
            "quartz", "quartz pdfcontext", "ios",
            "apache", "apache fop", "apache pdfbox",
            "libreoffice", "openoffice",
            "chrome", "chromium", "google chrome",
            "firefox", "mozilla",
            
            # Открытые библиотеки для генерации PDF
            "openhtmltopdf", "openhtmltopdf.com",
            "openpdf",
            "wkhtmltopdf", "weasyprint",
            "prince", "prince xml",
            "pdfkit", "pdf.js",
            "reportlab", "pypdf", "pypdf2",
            "fpdf", "tcpdf",
            "pdfsharp",
            
            # Мобильные платформы
            "android", "android pdf",
            "ios pdf", "ios version",
            
            # Банковские специфичные (могут быть в метаданных)
            "sberbank", "сбербанк", "sberbank pdf",
            "vtb", "втб", "vtb pdf",
            "tinkoff", "тинькофф", "т-банк", "tinkoff pdf",
            "alfabank", "альфабанк", "альфа-банк", "alfa pdf",
            "raiffeisen", "райффайзен", "raiffeisen pdf",
            "psb", "псб", "промсвязьбанк", "psb pdf",
            "ozon", "озон", "ozon pdf",
            
            # Белорусские банки
            "belarusbank", "беларусбанк", "беларусбанк pdf",
            "bps-sberbank", "бпс-сбербанк", "бпс-сбербанк pdf",
            "priorbank", "приорбанк", "приорбанк pdf",
            "belinvestbank", "белинвестбанк",
            "mtbank", "мтбанк",
            "belgazprombank", "белгазпромбанк",
        ]
        
        # Подозрительные producers (явно указывают на подделку)
        self.suspicious_producers = [
            # Существующие
            "fake pdf", "fake pdf maker", "pdf forger",
            "pdf generator", "custom pdf tool",
            "document manipulator", "document converter",
            "unknown pdf creator", "unknown software",
            "pdf editor", "pdf modifier",
            "test pdf", "demo pdf",
            "generated pdf", "modified pdf",
            
            # Графические редакторы (банки не используют для генерации чеков)
            "canva", "adobe photoshop", "photoshop", "gimp", "paint", "paint.net",
            "coreldraw", "inkscape", "affinity",
            
            # Текстовые редакторы (банки не используют для генерации чеков)
            "microsoft word", "ms word", "word", "libreoffice writer", "openoffice writer",
            "google docs", "pages", "wordpad",
            
            # Другие подозрительные инструменты
            "snagit", "greenshot", "screenshot", "print to pdf",
        ]

    def extract_all_data(
        self, pdf_path: str, parser_context: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """Извлекает максимум данных из PDF чека"""
        parser_context = parser_context or {}
        try:
            # 1. Текстовое извлечение
            text_data = self._extract_text_data(pdf_path)

            # 2. Метаданные PDF
            metadata = self._extract_metadata(pdf_path)

            # 3. Изображения и OCR
            image_data = self._extract_image_data(pdf_path)
            # 3.1 Vision attention / visual features
            visual_data = self.extract_visual_features(pdf_path)
            if isinstance(image_data, dict) and isinstance(visual_data, dict):
                if visual_data.get("attention_heatmap") is not None:
                    image_data["attention_heatmap"] = visual_data.get("attention_heatmap")
                if visual_data.get("attention_quality") is not None:
                    image_data["attention_quality"] = visual_data.get("attention_quality")

            # 4. Структурный анализ
            structure_data = self._analyze_structure(pdf_path)

            text = text_data.get("full_text", "")

            # Визуальный банк (до security: нужен для _resolve_bank_key)
            visual_bank = None
            visual_confidence = 0.0
            try:
                from src.parsers.visual_bank_detector import VisualBankDetector

                detector = VisualBankDetector()
                visual_bank, visual_confidence, visual_details = detector.detect_bank(
                    pdf_path
                )

                if visual_confidence > 0.1:  # Минимальная уверенность
                    print(
                        f"🎯 Визуальный анализ: {visual_bank} (уверенность: {visual_confidence:.2f})"
                    )
            except Exception as e:
                print(f"⚠️ Ошибка визуального анализа: {e}")

            issuer_window = self._issuer_text_for_bank_detection(text)
            issuer_bank = (
                self._extract_bank(issuer_window, treat_sbp_as_sber=False)
                if issuer_window.strip()
                else "Неизвестно"
            )
            text_bank = self._extract_bank(text)

            ensemble_bank = None
            ensemble_confidence = 0.0
            try:
                print("⚠️ Ensemble learning отключен для стабильности")
            except Exception as e:
                print(f"⚠️ Ошибка ensemble prediction: {e}")

            bank = self._resolve_bank_key(
                pdf_path,
                issuer_bank,
                text_bank,
                visual_bank,
                visual_confidence,
                ensemble_bank,
                ensemble_confidence,
            )

            allowlist = parser_context.get("pdf_metadata_allowlist")
            if allowlist is None:
                allowlist = []

            # 5. Анализ безопасности (после финального bank — см. аддендум планов)
            security_data = self._analyze_security(
                pdf_path,
                text_data,
                metadata,
                bank_key=bank,
                pdf_metadata_allowlist=allowlist,
            )

            # 6. ML признаки (has_bank по-прежнему из text analysis; добавлены bank_resolved_*)
            ml_features = self._extract_ml_features(
                text_data,
                metadata,
                image_data,
                bank_resolved=bank,
                bank_allowlist_matched=bool(
                    security_data.get("bank_allowlist_matched")
                ),
                security_data=security_data,
            )
            if isinstance(ml_features, dict) and isinstance(visual_data, dict):
                if visual_data.get("attention_heatmap") is not None:
                    ml_features["attention_heatmap"] = visual_data.get("attention_heatmap")
                if visual_data.get("attention_quality") is not None:
                    ml_features["attention_quality"] = visual_data.get("attention_quality")

            amount = self._extract_amount(text)
            date = self._extract_date(text)
            time = self._extract_time(text)
            status = self._extract_status(text)
            card_number = self._extract_card_number(text)
            receipt_number = self._extract_receipt_number(text)

            # 8. Создаем operation_dt
            operation_dt = None
            if date and time:
                try:
                    # Пытаемся объединить дату и время
                    if "." in date:
                        date_parts = date.split(".")
                        if len(date_parts) == 3:
                            day, month, year = date_parts
                            if len(year) == 2:
                                year = "20" + year
                            operation_dt = (
                                f"{year}-{month.zfill(2)}-{day.zfill(2)} {time}"
                            )
                except:
                    pass

            return {
                # Основные поля для совместимости
                "bank": bank or "Неизвестно",
                "amount": amount,
                "date": date,
                "time": time,
                "status": status,
                "card_number": card_number,
                "receipt_number": receipt_number,
                "operation_dt": operation_dt,
                # Детальные данные
                "text_data": text_data,
                "metadata": metadata,
                "image_data": image_data,
                "structure_data": structure_data,
                "security_data": security_data,
                "features": ml_features,
                "extraction_timestamp": datetime.now().isoformat(),
                "file_hash": self._calculate_file_hash(pdf_path),
            }

        except Exception as e:
            return {"error": str(e), "extraction_timestamp": datetime.now().isoformat()}

    def _extract_text_data(self, pdf_path: str) -> Dict[str, Any]:
        """Извлекает и анализирует текст"""
        try:
            with fitz.open(pdf_path) as doc:
                full_text = ""
                pages_data = []

                for page_num, page in enumerate(doc):
                    page_text = page.get_text()
                    full_text += page_text

                    # Извлекаем блоки текста с координатами
                    blocks = page.get_text("dict")
                    pages_data.append(
                        {
                            "page_number": page_num + 1,
                            "text": page_text,
                            "blocks": blocks,
                            "char_count": len(page_text),
                        }
                    )

                # Анализируем извлеченный текст
                analyzed_data = self._analyze_text(full_text)

                return {
                    "full_text": full_text,
                    "pages": pages_data,
                    "total_pages": len(doc),
                    "total_chars": len(full_text),
                    "analysis": analyzed_data,
                }

        except Exception as e:
            return {"error": str(e)}

    def _analyze_text(self, text: str) -> Dict[str, Any]:
        """Анализирует извлеченный текст"""
        analysis = {
            "bank": self._extract_bank(text),
            "amount": self._extract_amount(text),
            "date": self._extract_date(text),
            "time": self._extract_time(text),
            "card_number": self._extract_card_number(text),
            "receipt_number": self._extract_receipt_number(text),
            "status": self._extract_status(text),
            "merchant": self._extract_merchant(text),
            "category": self._extract_category(text),
            "keywords": self._extract_keywords(text),
            "language": self._detect_language(text),
            "confidence_scores": {},
        }

        # Вычисляем уверенность в извлеченных данных
        for key, value in analysis.items():
            if key not in ["keywords", "language", "confidence_scores"]:
                analysis["confidence_scores"][key] = self._calculate_confidence(
                    value, text
                )

        return analysis

    def _issuer_text_for_bank_detection(self, text: str) -> str:
        """
        Фрагменты текста, где обычно указан банк-эмитент (отправитель / шапка),
        без нижней части квитанции с банком получателя.
        """
        if not text or not str(text).strip():
            return ""
        raw = str(text)
        lines = [ln for ln in raw.splitlines() if ln.strip()]
        cut_idx = len(lines)
        for i, ln in enumerate(lines):
            ll = ln.lower()
            if "банк получателя" in ll:
                cut_idx = min(cut_idx, i)
                break
        issuer_lines = lines[:cut_idx]

        parts: list[str] = []
        for m in re.finditer(
            r"(?is)банк\s+отправител[я]?[^:\n]{0,28}:?\s*([^\n\r]+)",
            raw,
        ):
            g = (m.group(1) or "").strip()
            if len(g) >= 2:
                parts.append(g)
        if issuer_lines:
            head_n = max(6, min(24, len(issuer_lines)))
            parts.append("\n".join(issuer_lines[:head_n]))
        return "\n".join(parts)

    def _extract_bank(self, text: str, *, treat_sbp_as_sber: bool = True) -> str:
        """Извлекает банк из текста с улучшенной логикой."""
        text_lower = text.lower()

        # Сначала явные паттерны (без fb@tbank.ru — он часто относится к получателю, а не к эмитенту).
        if "комиссия псб" in text_lower:
            return "ПСБ"
        elif "райффайзен" in text_lower:
            return "Райффайзен"
        elif (
            "яндекс банк" in text_lower
            or "yandex bank" in text_lower
            or "яндекс" in text_lower
            or "yoomoney" in text_lower
            or "юмани" in text_lower
        ):
            return "Яндекс Банк"
        elif "втб" in text_lower or "vtb" in text_lower:
            return "ВТБ"

        # Более гибкие паттерны (без требования "банк" после названия)
        sber_hit = "сбербанк" in text_lower or "sberbank" in text_lower
        if treat_sbp_as_sber:
            sber_hit = sber_hit or "сбп" in text_lower
        if sber_hit:
            return "Сбербанк"
        elif "альфабанк" in text_lower or "альфа-банк" in text_lower or "alfabank" in text_lower:
            return "Альфабанк"
        elif "псб" in text_lower or "промсвязьбанк" in text_lower:
            return "ПСБ"
        elif "т-банк" in text_lower or "tinkoff" in text_lower or "тинькофф" in text_lower:
            return "Т-Банк"
        elif "втб" in text_lower or "vtb" in text_lower:
            return "ВТБ"
        elif "райффайзен" in text_lower or "raiffeisen" in text_lower:
            return "Райффайзен"
        elif "ozon" in text_lower or "озон" in text_lower:
            return "Ozon"
        elif (
            "яндекс банк" in text_lower
            or "yandex bank" in text_lower
            or "яндекс" in text_lower
            or "yoomoney" in text_lower
            or "юмани" in text_lower
        ):
            return "Яндекс Банк"

        if "ВБРР" in text:  # ВТБ Банк Рабочих и Работодателей
            return "ВТБ"

        # Слабый маркер Т-Банка: e-mail в теле СБП часто у получателя, не у эмитента.
        if "fb@tbank.ru" in text:
            return "Т-Банк"

        return "Неизвестно"

    def _extract_amount(self, text: str) -> float:
        """Извлекает сумму чека: контекстные паттерны приоритетнее общих."""
        if not text:
            return None

        def _parse_amount(raw: str) -> float | None:
            try:
                amount = float(raw.replace(" ", "").replace("\u00a0", "").replace(",", "."))
                if 0.01 <= amount <= 1000000:
                    return amount
            except ValueError:
                return None
            return None

        def _has_negative_context(full_text: str, start: int, end: int) -> bool:
            line_start = full_text.rfind("\n", 0, start) + 1
            line_end = full_text.find("\n", end)
            if line_end == -1:
                line_end = len(full_text)
            window = full_text[line_start:line_end].lower()
            negative_tokens = ("комис", "кэшбэк", "бонус", "остаток", "лимит", "доступно")
            return any(t in window for t in negative_tokens)

        # Highest-priority contextual patterns for transfer receipts.
        contextual_patterns = [
            r"(?i)\b(?:к\s*списанию|сумма\s*операции|сумма\s*перевода|сумма\s*платежа)\b[:\s]*([0-9]+(?:[ \u00a0][0-9]{3})*(?:[.,][0-9]{1,2})?)\s*(?:₽|руб(?:\.|лей)?|r(?:ub)?)?",
            r"(?i)\b(?:оплачено|итог|сумма|итого|к\s*оплате)\b[:\s]*([0-9]+(?:[ \u00a0][0-9]{3})*(?:[.,][0-9]{1,2})?)\s*(?:₽|руб(?:\.|лей)?|r(?:ub)?)?",
            r"(?i)\b(?:всего|списано|перевод)\b[:\s]*([0-9]+(?:[ \u00a0][0-9]{3})*(?:[.,][0-9]{1,2})?)\s*(?:₽|руб(?:\.|лей)?|r(?:ub)?)?",
        ]
        for pattern in contextual_patterns:
            for match in re.finditer(pattern, text, re.IGNORECASE):
                if _has_negative_context(text, match.start(1), match.end(1)):
                    continue
                val = _parse_amount(match.group(1))
                if val is not None:
                    return val

        # Fallback: currency-marked amounts, pick the first occurrence in text order.
        currency_patterns = [
            r"([0-9]+(?:[ \u00a0][0-9]{3})*(?:[.,][0-9]{1,2})?)\s*(?:₽|руб(?:\.|лей)?|r(?:ub)?)",
            r"([0-9]+[.,][0-9]{1,2})\s*(?:₽|руб(?:\.|лей)?|r(?:ub)?)",
        ]
        for pattern in currency_patterns:
            for match in re.finditer(pattern, text, re.IGNORECASE):
                if _has_negative_context(text, match.start(1), match.end(1)):
                    continue
                val = _parse_amount(match.group(1))
                if val is not None:
                    return val

        # Last fallback: first decimal-like number in the check text.
        for match in re.finditer(r"([0-9]+[.,][0-9]{1,2})", text, re.IGNORECASE):
            if _has_negative_context(text, match.start(1), match.end(1)):
                continue
            val = _parse_amount(match.group(1))
            if val is not None:
                return val

        return None

    def _extract_operation_status(self, text: str) -> str:
        """Извлекает реальный статус операции из текста"""
        if not text:
            return "Неизвестно"
        
        text_lower = text.lower()
        
        # Паттерны для статусов с приоритетом
        if any(word in text_lower for word in ["успешно", "выполнен", "оплачено", "завершен", "success", "completed"]):
            return "Успешно выполнен"
        elif any(word in text_lower for word in ["отклонен", "отказ", "ошибка", "неудачно", "declined", "failed", "error"]):
            return "Отклонен"
        elif any(word in text_lower for word in ["ожидание", "обработка", "в процессе", "processing", "pending"]):
            return "В обработке"
        elif "перевод" in text_lower:
            return "Перевод"
        elif "платеж" in text_lower or "payment" in text_lower:
            return "Платеж"
        elif "покупка" in text_lower or "purchase" in text_lower:
            return "Покупка"
        elif "возврат" in text_lower or "refund" in text_lower:
            return "Возврат"
        elif "пополнение" in text_lower:
            return "Пополнение"
        else:
            return "Неизвестно"

    def _extract_date(self, text: str) -> str:
        """Извлекает дату с улучшенной логикой"""
        # Более гибкие паттерны дат
        date_patterns = [
            r'\b(\d{1,2})[./](\d{1,2})[./](\d{2,4})\b',  # DD.MM.YYYY или DD/MM/YYYY
            r'\b(\d{2,4})[./](\d{1,2})[./](\d{1,2})\b',  # YYYY.MM.DD
            r'\b(\d{1,2})\s+(января|февраля|марта|апреля|мая|июня|июля|августа|сентября|октября|ноября|декабря)\s+(\d{2,4})\b'
        ]
        
        for pattern in date_patterns:
            matches = re.findall(pattern, text, re.IGNORECASE)
            if matches:
                try:
                    # Пытаемся распарсить найденную дату
                    date_str = matches[0]
                    if isinstance(date_str, tuple):
                        date_str = '.'.join(date_str)
                    
                    # Различные форматы
                    for fmt in ["%d.%m.%Y", "%d/%m/%Y", "%d.%m.%y", "%d/%m/%y", "%Y.%m.%d", "%Y/%m/%d"]:
                        try:
                            parsed_date = datetime.strptime(date_str, fmt)
                            return parsed_date.strftime("%Y-%m-%d")
                        except:
                            continue
                except:
                    continue
        
        # Возвращаем None если дата не найдена
        return None

    def _extract_time(self, text: str) -> str:
        """Извлекает время с улучшенной логикой"""
        # Более точные паттерны времени с валидацией
        time_patterns = [
            r'\b(\d{1,2}):(\d{2}):(\d{2})\b',  # HH:MM:SS
            r'\b(\d{1,2}):(\d{2})\b',           # HH:MM
            r'\b(\d{1,2})\.(\d{2})\b',          # HH.MM (только рядом с датой)
        ]
        
        for pattern in time_patterns:
            matches = re.findall(pattern, text)
            if matches:
                time_str = matches[-1]
                if isinstance(time_str, tuple):
                    time_str = ':'.join(time_str)
                
                # Валидация времени
                try:
                    parts = time_str.replace('.', ':').split(':')
                    hours = int(parts[0])
                    minutes = int(parts[1]) if len(parts) > 1 else 0
                    
                    if 0 <= hours <= 23 and 0 <= minutes <= 59:
                        return f"{hours:02d}:{minutes:02d}"
                except (ValueError, IndexError):
                    continue
        
        return None  # Вместо fallback на текущее время

    def _extract_card_number(self, text: str) -> str:
        """Извлекает номер карты"""
        for pattern in self.patterns["cards"]:
            matches = re.findall(pattern, text)
            if matches:
                return matches[-1]
        return None

    def _extract_receipt_number(self, text: str) -> str:
        """Извлекает номер чека"""
        for pattern in self.patterns["receipts"]:
            matches = re.findall(pattern, text)
            if matches:
                return matches[-1]
        return None

    def _extract_status(self, text: str) -> str:
        """Извлекает статус операции"""
        for pattern in self.patterns["statuses"]:
            match = re.search(pattern, text)
            if match:
                return match.group(1)
        return None

    def _extract_merchant(self, text: str) -> str:
        """Извлекает информацию о мерчанте"""
        for pattern in self.patterns["merchants"]:
            matches = re.findall(pattern, text)
            if matches:
                return matches[-1]
        return None

    def _extract_category(self, text: str) -> str:
        """Определяет категорию операции"""
        for pattern in self.patterns["categories"]:
            match = re.search(pattern, text)
            if match:
                return match.group(1)
        return None

    def _extract_keywords(self, text: str) -> List[str]:
        """Извлекает ключевые слова"""
        keywords = []
        # Ищем важные слова
        important_words = [
            "оплата",
            "покупка",
            "перевод",
            "снятие",
            "пополнение",
            "комиссия",
            "возврат",
            "отмена",
            "блокировка",
        ]

        for word in important_words:
            if word.lower() in text.lower():
                keywords.append(word)

        return keywords

    def _detect_language(self, text: str) -> str:
        """Определяет язык текста"""
        cyrillic_count = len(re.findall(r"[а-яё]", text.lower()))
        latin_count = len(re.findall(r"[a-z]", text.lower()))

        if cyrillic_count > latin_count:
            return "ru"
        elif latin_count > cyrillic_count:
            return "en"
        else:
            return "mixed"

    def _determine_bank_from_filename(self, pdf_path: str) -> str:
        """Определяет банк по имени файла как fallback"""
        filename = os.path.basename(pdf_path).lower()
        
        if 'sber' in filename:
            return 'Сбербанк'
        elif 'tbank' in filename:
            return 'Т-Банк'
        elif 'vtb' in filename:
            return 'ВТБ'
        elif 'alfa' in filename:
            return 'Альфабанк'
        elif 'psb' in filename:
            return 'ПСБ'
        elif 'raufazen' in filename:
            return 'Райффайзен'
        elif 'ozon' in filename:
            return 'Ozon'
        else:
            return 'Неизвестно'

    def _calculate_confidence(self, value: Any, text: str) -> float:
        """Вычисляет уверенность в извлеченном значении"""
        if value is None:
            return 0.0

        # Простая эвристика для уверенности
        if isinstance(value, str) and len(value) > 0:
            return min(1.0, len(value) / 10.0)
        elif isinstance(value, (int, float)) and value > 0:
            return 0.8
        else:
            return 0.5

    def _extract_metadata(self, pdf_path: str) -> Dict[str, Any]:
        """Извлекает метаданные PDF"""
        try:
            with pikepdf.open(pdf_path) as pdf:
                meta = pdf.docinfo
                return {
                    "producer": str(meta.get("/Producer", "")),
                    "creator": str(meta.get("/Creator", "")),
                    "title": str(meta.get("/Title", "")),
                    "author": str(meta.get("/Author", "")),
                    "subject": str(meta.get("/Subject", "")),
                    "keywords": str(meta.get("/Keywords", "")),
                    "created": str(meta.get("/CreationDate", "")),
                    "modified": str(meta.get("/ModDate", "")),
                    "pdf_version": str(pdf.pdf_version),
                    "page_count": len(pdf.pages),
                    "file_size": (
                        os.path.getsize(pdf_path) if os.path.exists(pdf_path) else 0
                    ),
                }
        except Exception as e:
            return {"error": str(e)}

    def _extract_image_data(self, pdf_path: str) -> Dict[str, Any]:
        """Извлекает данные из изображений с помощью OCR"""
        try:
            with fitz.open(pdf_path) as doc:
                images_data = []

                from src.verification.visual_config import get_visual_pdf_dpi

                dpi = float(get_visual_pdf_dpi())
                mat = fitz.Matrix(dpi / 72.0, dpi / 72.0)
                for page_num, page in enumerate(doc):
                    # Тот же DPI, что и unified raster / vision preprocess — координаты OCR совпадают с растром
                    pix = page.get_pixmap(matrix=mat)
                    img_data = pix.tobytes("png")

                    # Конвертируем в PIL Image
                    img = Image.open(io.BytesIO(img_data))

                    # OCR
                    try:
                        ocr_text = pytesseract.image_to_string(img, lang="rus+eng")
                        ocr_data = pytesseract.image_to_data(
                            img, output_type=pytesseract.Output.DICT
                        )
                    except:
                        ocr_text = ""
                        ocr_data = {}

                    images_data.append(
                        {
                            "page_number": page_num + 1,
                            "ocr_text": ocr_text,
                            "ocr_data": ocr_data,
                            "image_size": img.size,
                            "confidence": self._calculate_ocr_confidence(ocr_data),
                        }
                    )

                return {
                    "pages": images_data,
                    "total_ocr_text": "".join([p["ocr_text"] for p in images_data]),
                }

        except Exception as e:
            return {"error": str(e)}

    def _calculate_ocr_confidence(self, ocr_data: Dict) -> float:
        """Вычисляет уверенность OCR"""
        if not ocr_data or "conf" not in ocr_data:
            return 0.0

        confidences = [int(conf) for conf in ocr_data["conf"] if int(conf) > 0]
        if not confidences:
            return 0.0

        return sum(confidences) / len(confidences) / 100.0

    def _analyze_structure(self, pdf_path: str) -> Dict[str, Any]:
        """Анализирует структуру PDF"""
        try:
            with fitz.open(pdf_path) as doc:
                structure = {"page_count": len(doc), "pages": []}

                for page_num, page in enumerate(doc):
                    # Анализируем блоки текста
                    blocks = page.get_text("dict")
                    text_blocks = [
                        block for block in blocks["blocks"] if "lines" in block
                    ]

                    # Анализируем изображения
                    image_list = page.get_images()

                    # Анализируем шрифты
                    fonts = set()
                    for block in text_blocks:
                        for line in block["lines"]:
                            for span in line["spans"]:
                                fonts.add(span["font"])

                    structure["pages"].append(
                        {
                            "page_number": page_num + 1,
                            "text_blocks_count": len(text_blocks),
                            "images_count": len(image_list),
                            "fonts": list(fonts),
                            "has_tables": self._detect_tables(blocks),
                            "layout_complexity": self._calculate_layout_complexity(
                                blocks
                            ),
                        }
                    )

                return structure

        except Exception as e:
            return {"error": str(e)}

    def _detect_tables(self, blocks: Dict) -> bool:
        """Определяет наличие таблиц"""
        # Простая эвристика для определения таблиц
        for block in blocks.get("blocks", []):
            if "lines" in block:
                lines = block["lines"]
                if len(lines) > 2:  # Если больше 2 строк, возможно таблица
                    return True
        return False

    def _calculate_layout_complexity(self, blocks: Dict) -> float:
        """Вычисляет сложность макета"""
        text_blocks = [block for block in blocks.get("blocks", []) if "lines" in block]
        if not text_blocks:
            return 0.0

        # Считаем количество блоков и строк
        total_blocks = len(text_blocks)
        total_lines = sum(len(block["lines"]) for block in text_blocks)

        # Нормализуем сложность
        complexity = (total_blocks * 0.3 + total_lines * 0.7) / 100.0
        return min(1.0, complexity)

    def _resolve_bank_key(
        self,
        pdf_path: str,
        issuer_bank: str,
        text_bank: str,
        visual_bank: Any,
        visual_confidence: float,
        ensemble_bank: Any,
        ensemble_confidence: float,
    ) -> str:
        """Итоговый банк (эмитент > весь текст > визуал > ensemble > имя файла)."""
        if issuer_bank and issuer_bank != "Неизвестно":
            return issuer_bank
        if text_bank and text_bank != "Неизвестно":
            return text_bank
        if (
            visual_bank
            and str(visual_bank) != "Неизвестно"
            and float(visual_confidence or 0.0) >= 0.75
        ):
            return str(visual_bank)
        if ensemble_bank and float(ensemble_confidence or 0.0) > 0.3:
            return str(ensemble_bank)
        return self._determine_bank_from_filename(pdf_path)

    @staticmethod
    def _is_ios_pdf_metadata(metadata: Dict[str, Any]) -> bool:
        """Эвристика канала iOS (Quartz / iOS Version) для allowlist channel=ios."""
        c = (metadata.get("creator") or "").lower()
        p = (metadata.get("producer") or "").lower()
        blob = f"{c} {p}"
        if "quartz pdfcontext" in blob or "quartz" in blob:
            return True
        if "ios version" in blob and "build" in blob:
            return True
        return False

    @staticmethod
    def _hay_metadata_match(match_kind: str, pattern: str, hay: str) -> bool:
        if not pattern or not pattern.strip() or not hay:
            return False
        mk = (match_kind or "substring").lower()
        if mk == "regex":
            try:
                return bool(re.search(pattern, hay, re.IGNORECASE))
            except re.error:
                return False
        return pattern.lower() in hay.lower()

    @staticmethod
    def _pdf_metadata_rule_matches_field(
        field: str, match_kind: str, pattern: str, producer: str, creator: str
    ) -> bool:
        if not pattern or not pattern.strip():
            return False
        mk = (match_kind or "substring").lower()
        fl = (field or "producer").lower()
        p = AdvancedCheckParser._hay_metadata_match
        if fl == "producer":
            return p(mk, pattern, producer)
        if fl == "creator":
            return p(mk, pattern, creator)
        if fl == "both":
            return p(mk, pattern, producer) and p(mk, pattern, creator)
        if fl in ("producer_or_creator",):
            return p(mk, pattern, producer) or p(mk, pattern, creator)
        return p(mk, pattern, producer)

    def _bank_pdf_metadata_allowlist_match(
        self,
        bank_key: str,
        metadata: Dict[str, Any],
        rules: Optional[List[Dict[str, Any]]],
    ) -> bool:
        if not rules or not bank_key or bank_key == "Неизвестно":
            return False
        is_ios = self._is_ios_pdf_metadata(metadata)
        producer = (metadata.get("producer") or "").strip()
        creator = (metadata.get("creator") or "").strip()
        for raw in rules:
            if not isinstance(raw, dict):
                continue
            if not raw.get("enabled", True):
                continue
            if str(raw.get("bank_key") or "").strip() != str(bank_key).strip():
                continue
            ch = str(raw.get("channel") or "any").lower()
            if ch == "ios" and not is_ios:
                continue
            if ch == "desktop" and is_ios:
                continue
            if self._pdf_metadata_rule_matches_field(
                str(raw.get("field") or "producer"),
                str(raw.get("match_kind") or "substring"),
                str(raw.get("pattern") or ""),
                producer,
                creator,
            ):
                return True
        return False

    def _analyze_security(
        self,
        pdf_path: str,
        text_data: Dict,
        metadata: Dict,
        bank_key: Optional[str] = None,
        pdf_metadata_allowlist: Optional[List[Dict[str, Any]]] = None,
    ) -> Dict[str, Any]:
        """Анализирует признаки подделки"""
        security_analysis: Dict[str, Any] = {
            "suspicious_producer": False,
            "suspicious_metadata": False,
            "suspicious_structure": False,
            "suspicious_content": False,
            "risk_score": 0.0,
            "red_flags": [],
            "bank_allowlist_matched": False,
        }

        effective_bank = (bank_key or "").strip() or (
            text_data.get("analysis", {}) or {}
        ).get("bank", "")
        bank_lower = str(effective_bank).lower()
        bank_allowlist_matched = self._bank_pdf_metadata_allowlist_match(
            str(effective_bank or "").strip(),
            metadata,
            pdf_metadata_allowlist,
        )
        security_analysis["bank_allowlist_matched"] = bank_allowlist_matched

        # Проверяем producer - только явно подозрительные случаи
        producer_raw = metadata.get("producer") or ""
        producer = producer_raw.lower()

        # Проверка на пустой producer
        if not producer or producer.strip() == "":
            if bank_allowlist_matched:
                # Allowlist покрыл метаданные (часто creator / iOS при пустом producer).
                pass
            else:
                security_analysis["red_flags"].append(
                    "Отсутствует информация о producer в метаданных"
                )
                security_analysis["suspicious_metadata"] = True
                security_analysis["risk_score"] += 0.1  # Небольшой штраф
        elif producer:
            is_suspicious = False

            # 1. Глобальные доверенные producers (whitelist) — только для пропуска blacklist
            is_trusted = any(
                re.search(
                    r"(?:^|[^\w])" + re.escape(tp.lower()) + r"(?:[^\w]|$)",
                    producer,
                    re.IGNORECASE,
                )
                for tp in self.trusted_producers
            )
            skip_blacklist = is_trusted or bank_allowlist_matched

            if not skip_blacklist:
                creator_raw = metadata.get("creator") or ""
                creator_lower = str(creator_raw).lower()
                scan_targets = [producer]
                if creator_lower.strip():
                    scan_targets.append(creator_lower)

                # 2. Blacklist по producer и creator (Creator/Producer в PDF часто раздельны)
                for suspicious_prod in self.suspicious_producers:
                    sp = suspicious_prod.lower()
                    for blob in scan_targets:
                        if re.search(
                            r"(?:^|[^\w])" + re.escape(sp) + r"(?:[^\w]|$)",
                            blob,
                            re.IGNORECASE,
                        ):
                            is_suspicious = True
                            security_analysis["red_flags"].append(
                                "Подозрительный producer/creator в метаданных: "
                                f"{metadata.get('producer', '')!r} / {metadata.get('creator', '')!r}"
                            )
                            break
                    if is_suspicious:
                        break

            # 3. Несоответствие банка и producer: даже при «глобально доверенном» producer
            #    проверяем, если банк не подтверждён allowlist (иначе легитимный канал банка).
            if not bank_allowlist_matched and not is_suspicious and bank_lower:
                for other_bank, expected_prods in self.producer_map.items():
                    if other_bank.lower() != bank_lower:
                        for exp_prod in expected_prods:
                            exp_prod_lower = exp_prod.lower()
                            if (
                                re.search(
                                    r"(?:^|[^\w])"
                                    + re.escape(exp_prod_lower)
                                    + r"(?:[^\w]|$)",
                                    producer,
                                    re.IGNORECASE,
                                )
                                and exp_prod_lower not in self.trusted_producers
                            ):
                                is_suspicious = True
                                security_analysis["red_flags"].append(
                                    f"Producer указывает на {other_bank}, "
                                    f"но банк определен как {effective_bank}"
                                )
                                break
                        if is_suspicious:
                            break

            if is_suspicious:
                security_analysis["suspicious_producer"] = True
                security_analysis["risk_score"] += 0.3

        # Проверяем метаданные
        if metadata.get("created") and metadata.get("modified"):
            try:
                created = self._parse_pdf_date(metadata["created"])
                modified = self._parse_pdf_date(metadata["modified"])
                if created and modified and modified < created:
                    security_analysis["suspicious_metadata"] = True
                    security_analysis["red_flags"].append(
                        "Дата модификации раньше даты создания"
                    )
                    security_analysis["risk_score"] += 0.2
            except:
                pass

        # Проверяем содержимое
        text = text_data.get("full_text", "")
        if text:
            # Проверяем на подозрительные паттерны
            suspicious_patterns = [
                r"(?i)(подделка|fake|фальшивка)",
                r"(?i)(тест|test|пример)",
                r"(?i)(демо|demo)",
            ]

            for pattern in suspicious_patterns:
                if re.search(pattern, text):
                    security_analysis["suspicious_content"] = True
                    security_analysis["red_flags"].append(
                        f"Подозрительное содержимое: {pattern}"
                    )
                    security_analysis["risk_score"] += 0.2

        # Нормализуем risk_score
        security_analysis["risk_score"] = min(1.0, security_analysis["risk_score"])

        return security_analysis

    def _parse_pdf_date(self, date_str: str) -> datetime:
        """Парсит дату из PDF метаданных"""
        if not date_str:
            return None

        if date_str.startswith("D:"):
            date_str = date_str[2:]

        try:
            return datetime.strptime(date_str[:14], "%Y%m%d%H%M%S")
        except:
            return None

    def _extract_ml_features(
        self,
        text_data: Dict,
        metadata: Dict,
        image_data: Dict,
        bank_resolved: Optional[str] = None,
        bank_allowlist_matched: bool = False,
        security_data: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Извлекает признаки для ML модели"""
        features: Dict[str, Any] = {}

        # Базовые признаки (has_bank — по-прежнему из полнотекстового analysis, без смены семантики)
        features["has_bank"] = 1 if text_data.get("analysis", {}).get("bank") else 0
        rb = (bank_resolved or "").strip()
        features["bank_resolved_has"] = (
            1 if rb and rb != "Неизвестно" else 0
        )
        features["bank_allowlist_matched"] = 1 if bank_allowlist_matched else 0
        features["has_amount"] = 1 if text_data.get("analysis", {}).get("amount") else 0
        features["has_date"] = 1 if text_data.get("analysis", {}).get("date") else 0
        features["has_time"] = 1 if text_data.get("analysis", {}).get("time") else 0
        features["has_card"] = (
            1 if text_data.get("analysis", {}).get("card_number") else 0
        )
        features["has_receipt"] = (
            1 if text_data.get("analysis", {}).get("receipt_number") else 0
        )

        # Расширенные признаки из анализа
        analysis = text_data.get("analysis", {})
        features["amount"] = analysis.get("amount", 0.0)
        features["reference"] = 1 if "справка" in str(analysis.get("status", "")).lower() else 0
        features["training"] = 1 if "обучение" in str(analysis.get("status", "")).lower() else 0
        
        # Признаки доверенности producer
        producer = metadata.get("producer", "").lower()
        # Используем обновленный список доверенных producers с более гибкой проверкой (работает с символами типа ®)
        features["producer_trusted"] = 1 if any(
            re.search(
                r'(?:^|[^\w])' + re.escape(tp.lower()) + r'(?:[^\w]|$)',
                producer,
                re.IGNORECASE
            )
            for tp in self.trusted_producers
        ) else 0
        
        # Признаки времени
        if analysis.get("time"):
            try:
                time_parts = analysis["time"].split(":")
                features["hour"] = int(time_parts[0]) if len(time_parts) > 0 else 0
                features["minute"] = int(time_parts[1]) if len(time_parts) > 1 else 0
                features["is_business_hours"] = 1 if 9 <= features["hour"] <= 18 else 0
            except:
                features["hour"] = 0
                features["minute"] = 0
                features["is_business_hours"] = 0
        else:
            features["hour"] = 0
            features["minute"] = 0
            features["is_business_hours"] = 0
        
        # Признаки даты
        if analysis.get("date"):
            try:
                from datetime import datetime
                date_obj = datetime.strptime(analysis["date"], "%Y-%m-%d")
                features["day_of_week"] = date_obj.weekday()
                features["is_weekend"] = 1 if date_obj.weekday() >= 5 else 0
                features["month"] = date_obj.month
                features["year"] = date_obj.year
            except:
                features["day_of_week"] = 0
                features["is_weekend"] = 0
                features["month"] = 0
                features["year"] = 0
        else:
            features["day_of_week"] = 0
            features["is_weekend"] = 0
            features["month"] = 0
            features["year"] = 0

        # Признаки producer
        producer = metadata.get("producer", "")
        features["has_producer"] = 1 if producer else 0
        features["producer_length"] = len(producer) if producer else 0

        # Признаки структуры
        features["page_count"] = metadata.get("page_count", 0)
        features["text_length"] = text_data.get("total_chars", 0)
        features["language"] = (
            1 if text_data.get("analysis", {}).get("language") == "ru" else 0
        )

        # Признаки безопасности
        security = security_data if security_data is not None else (
            text_data.get("security_data") or {}
        )
        features["risk_score"] = security.get("risk_score", 0.0)
        features["red_flags_count"] = len(security.get("red_flags", []))

        # OCR признаки
        if image_data and "pages" in image_data:
            ocr_confidences = [p.get("confidence", 0) for p in image_data["pages"]]
            features["avg_ocr_confidence"] = (
                sum(ocr_confidences) / len(ocr_confidences) if ocr_confidences else 0
            )
        else:
            features["avg_ocr_confidence"] = 0

        return features

    def _calculate_file_hash(self, pdf_path: str) -> str:
        """Вычисляет хеш файла"""
        try:
            with open(pdf_path, "rb") as f:
                return hashlib.md5(f.read()).hexdigest()
        except:
            return ""

    def _assess_attention_quality(self, attention_1d: Any) -> Dict[str, Any]:
        """Quality-gate для attention: контраст/дисперсия/доля горячих patch."""
        try:
            arr = np.asarray(attention_1d, dtype=float).reshape(-1)
            if arr.size < 4:
                return {"level": "low", "reason": "too_few_patches"}
            arr = np.nan_to_num(arr, nan=0.0, posinf=0.0, neginf=0.0)
            if np.max(arr) > 0:
                arr = arr / float(np.max(arr))
            std = float(np.std(arr))
            median = float(np.median(arr))
            p90 = float(np.percentile(arr, 90))
            hot_ratio = float(np.mean(arr >= 0.75))
            contrast = float((p90 + 1e-6) / (median + 1e-6))
            if std >= 0.16 and contrast >= 2.4 and hot_ratio >= 0.04:
                level = "high"
            elif std >= 0.09 and contrast >= 1.6 and hot_ratio >= 0.02:
                level = "medium"
            else:
                level = "low"
            return {
                "level": level,
                "std": round(std, 6),
                "contrast_top90_to_median": round(contrast, 6),
                "hot_ratio": round(hot_ratio, 6),
                "patches": int(arr.size),
            }
        except Exception as e:
            return {"level": "low", "reason": f"quality_error:{e}"}

    def extract_visual_features(self, pdf_path: str) -> Dict[str, Any]:
        """
        Извлекает визуальные признаки с помощью Vision AI
        
        Args:
            pdf_path: Путь к PDF файлу
        
        Returns:
            Словарь с визуальными признаками и предсказаниями
        """
        try:
            from src.ml.vision.vision_model import load_vision_model
            from src.ml.vision.image_preprocessor import preprocess_pdf_page
            from src.ml.vision.feature_extractor import extract_visual_features as extract_features
            from src.ml.vision.anomaly_detector import detect_anomalies
            from src.ml.vision.attention_visualizer import generate_attention_heatmap
            import numpy as np
            from PIL import Image
            
            # Загружаем модель
            model = load_vision_model(os.environ.get("VISUAL_ML_MODEL_PATH") or None)
            if model is None:
                # Если модель не загружена, возвращаем базовые признаки
                return self._extract_basic_visual_features(pdf_path)
            
            # Предобрабатываем PDF страницу
            image_tensor = preprocess_pdf_page(pdf_path, page_num=0)
            if image_tensor is None:
                return self._extract_basic_visual_features(pdf_path)
            
            # Конвертируем тензор в numpy для feature extraction
            # Берем первую страницу и убираем batch dimension
            image_np = image_tensor.squeeze(0).permute(1, 2, 0).numpy()
            # Денормализуем
            mean = np.array([0.485, 0.456, 0.406])
            std = np.array([0.229, 0.224, 0.225])
            image_np = image_np * std + mean
            image_np = np.clip(image_np, 0, 1)
            image_np = (image_np * 255).astype(np.uint8)
            
            # Извлекаем визуальные признаки
            visual_features = extract_features(image_np)
            
            # Детектируем аномалии
            anomalies = detect_anomalies(image_np, visual_features)
            
            # Предсказание модели
            authenticity_score, attention_weights, anomalies_dict = model.predict(
                image_tensor,
                return_attention=True
            )
            
            # Генерируем heatmap если есть attention weights
            attention_heatmap = None
            attention_maps = None
            attention_quality = {"level": "low", "reason": "attention_missing"}
            if attention_weights is not None:
                try:
                    attention_raw = attention_weights.detach().cpu().numpy()
                except Exception:
                    attention_raw = np.asarray(attention_weights)
                attention_maps = attention_raw.tolist()
                if attention_raw.ndim > 0:
                    # Ожидаем [batch, patches] или [patches]; приводим к 1D.
                    if attention_raw.ndim >= 2:
                        attention_1d = np.asarray(attention_raw[0]).reshape(-1)
                    else:
                        attention_1d = np.asarray(attention_raw).reshape(-1)
                    attention_quality = self._assess_attention_quality(attention_1d)
                    if attention_1d.size >= 4:
                        h_patches = int(np.sqrt(attention_1d.size))
                        w_patches = h_patches
                        if (
                            h_patches > 1
                            and h_patches * w_patches > 0
                            and attention_quality.get("level") in ("high", "medium")
                        ):
                            attention_2d = attention_1d[:h_patches * w_patches].reshape(h_patches, w_patches)
                            # Генерируем heatmap
                            attention_heatmap = generate_attention_heatmap(
                                image_np,
                                attention_2d,
                                method='gradcam'
                            )
                            try:
                                import fitz
                                import numpy as np
                                from src.ml.vision.image_preprocessor import remap_rgba_attention_canvas_to_page
                                from src.verification.visual_config import get_visual_pdf_dpi

                                dpi_v = float(get_visual_pdf_dpi())
                                doc_pg = fitz.open(pdf_path)
                                pix0 = doc_pg[0].get_pixmap(matrix=fitz.Matrix(dpi_v / 72.0, dpi_v / 72.0))
                                ow, oh = int(pix0.width), int(pix0.height)
                                doc_pg.close()
                                attn_u8 = np.asarray(attention_heatmap, dtype=np.uint8)
                                if attn_u8.ndim == 3 and attn_u8.shape[2] == 4 and ow > 0 and oh > 0:
                                    attention_heatmap = remap_rgba_attention_canvas_to_page(attn_u8, ow, oh)
                            except Exception as ex:
                                logger.warning("Attention remap to page space skipped: %s", ex)
            
            return {
                'visual_authenticity': authenticity_score,
                'attention_maps': attention_maps,
                'attention_quality': attention_quality,
                'attention_heatmap': attention_heatmap.tolist() if attention_heatmap is not None else None,
                'visual_anomalies': anomalies,
                'visual_features': visual_features,
                'model_anomalies': anomalies_dict
            }
            
        except ImportError as e:
            # Если модули Vision AI не доступны, используем базовые признаки
            logger.warning(f"Vision AI modules not available: {e}")
            return self._extract_basic_visual_features(pdf_path)
        except Exception as e:
            logger.error(f"Error extracting visual features: {e}")
            return self._extract_basic_visual_features(pdf_path)
    
    def _extract_basic_visual_features(self, pdf_path: str) -> Dict[str, Any]:
        """
        Базовое извлечение визуальных признаков без Vision AI
        
        Args:
            pdf_path: Путь к PDF файлу
        
        Returns:
            Базовые визуальные признаки
        """
        try:
            import fitz
            import numpy as np
            from PIL import Image
            
            doc = fitz.open(pdf_path)
            if len(doc) == 0:
                return {}
            
            page = doc[0]
            pix = page.get_pixmap(matrix=fitz.Matrix(2, 2))  # 2x zoom
            img = Image.frombytes("RGB", [pix.width, pix.height], pix.samples)
            img_array = np.array(img)
            
            doc.close()
            
            # Базовые признаки
            return {
                'visual_authenticity': 0.5,  # Неопределенность без модели
                'attention_maps': None,
                'attention_heatmap': None,
                'visual_anomalies': {},
                'visual_features': {
                    'image_width': img_array.shape[1],
                    'image_height': img_array.shape[0],
                    'mean_brightness': float(np.mean(img_array) / 255.0)
                },
                'model_anomalies': {}
            }
        except Exception as e:
            logger.error(f"Error extracting basic visual features: {e}")
            return {}


# Функция для обратной совместимости
def extract_features_and_verdicts(pdf_path: str) -> Tuple[Dict, Dict, Dict, List]:
    """Обратная совместимость с существующим кодом"""
    parser = AdvancedCheckParser()
    data = parser.extract_all_data(pdf_path)

    if "error" in data:
        return {}, {}, {}, ["Ошибка парсинга"]

    # Извлекаем основные поля
    analysis = data.get("text_data", {}).get("analysis", {})
    metadata = data.get("metadata", {})
    
    # Используем обновленный метод извлечения ML признаков
    text_data = data.get("text_data", {})
    image_data = data.get("image_data", {})
    features = parser._extract_ml_features(
        text_data,
        metadata,
        image_data,
        bank_resolved=data.get("bank"),
        bank_allowlist_matched=bool(
            (data.get("security_data") or {}).get("bank_allowlist_matched")
        ),
        security_data=data.get("security_data"),
    )

    # Формируем поля для базы данных
    fields = {
        "issuer_bank": analysis.get("bank"),
        "amount": analysis.get("amount"),
        "status_operation": analysis.get("status"),
        "date_str": analysis.get("date"),
        "time_str": analysis.get("time"),
        "operation_dt": None,
    }

    # Формируем operation_dt
    if analysis.get("date") and analysis.get("time"):
        try:
            dt = datetime.strptime(
                analysis["date"] + " " + analysis["time"], "%d.%m.%Y %H:%M"
            )
            fields["operation_dt"] = dt.isoformat()
        except:
            pass

    # Формируем метаданные
    metadata_result = {
        "producer": metadata.get("producer", ""),
        "created": metadata.get("created", ""),
        "modified": metadata.get("modified", ""),
        "creator": metadata.get("creator", ""),
        "title": metadata.get("title", ""),
        "author": metadata.get("author", ""),
        "pdf_version": metadata.get("pdf_version", ""),
        "page_count": metadata.get("page_count", 0),
        "file_size": metadata.get("file_size", 0),
    }

    # Формируем вердикты
    verdicts = []
    security = data.get("security_data", {})

    if security.get("suspicious_producer"):
        verdicts.append("Подозрительный producer")
    if security.get("suspicious_metadata"):
        verdicts.append("Подозрительные метаданные")
    if security.get("suspicious_content"):
        verdicts.append("Подозрительное содержимое")

    # Не добавляем "Оригинал" в вердикты - если проблем нет, список вердиктов пустой
    # Это логично означает отсутствие проблем

    return fields, metadata_result, features, verdicts
