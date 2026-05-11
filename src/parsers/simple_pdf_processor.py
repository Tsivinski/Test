#!/usr/bin/env python3
"""
Простой и надежный процессор PDF файлов
"""

import os
import re
from datetime import datetime
from typing import Any, Dict, List, Tuple

import fitz  # PyMuPDF


def simple_extract_text(pdf_path: str) -> str:
    """Простое извлечение текста из PDF"""
    try:
        doc = fitz.open(pdf_path)
        text = ""
        for page in doc:
            text += page.get_text()
        doc.close()
        return text
    except Exception as e:
        print(f"Ошибка извлечения текста: {e}")
        return ""


def simple_extract_metadata(pdf_path: str) -> Dict[str, Any]:
    """Простое извлечение метаданных"""
    try:
        doc = fitz.open(pdf_path)
        metadata = doc.metadata
        doc.close()
        return {
            "title": metadata.get("title", ""),
            "author": metadata.get("author", ""),
            "subject": metadata.get("subject", ""),
            "creator": metadata.get("creator", ""),
            "producer": metadata.get("producer", ""),
            "creationDate": metadata.get("creationDate", ""),
            "modDate": metadata.get("modDate", ""),
            "page_count": len(doc),
        }
    except Exception as e:
        print(f"Ошибка извлечения метаданных: {e}")
        return {}


def simple_extract_features_and_verdicts(
    pdf_path: str,
) -> Tuple[Dict, Dict, Dict, List]:
    """Простая и надежная функция извлечения данных"""
    print(f"🔄 Обработка PDF: {pdf_path}")

    try:
        # Извлекаем текст
        print("📄 Извлечение текста...")
        text = simple_extract_text(pdf_path)
        if not text:
            print("❌ Не удалось извлечь текст")
            return {}, {}, {}, []

        print(f"✅ Текст извлечен ({len(text)} символов)")

        # Извлекаем метаданные
        print("📊 Извлечение метаданных...")
        metadata = simple_extract_metadata(pdf_path)
        print("✅ Метаданные извлечены")

        # Определяем банк
        print("🏦 Определение банка...")
        issuer = None
        if "Сбербанк" in text or "Sberbank" in text or "СБП" in text:
            issuer = "Сбербанк"
        elif "Альфа" in text or "Alfa" in text:
            issuer = "Альфабанк"
        elif "ПСБ" in text or "Промсвязьбанк" in text:
            issuer = "ПСБ"
        elif "Т-Банк" in text or "Tinkoff" in text:
            issuer = "Т-Банк"
        elif "ВТБ" in text or "VTB" in text or "ВБРР" in text:
            issuer = "ВТБ"
        elif "Райффайзен" in text or "Raiffeisen" in text:
            issuer = "Райффайзен"

        print(f"🏦 Банк: {issuer or 'Не определен'}")

        # Извлекаем сумму
        print("💰 Извлечение суммы...")
        amount = None
        amount_patterns = [
            r"Сумма:\s*([\d\s,]+[.,]?\d*)\s?[₽руб]",
            r"Amount:\s*([\d\s,]+[.,]?\d*)\s?[₽руб]",
            r"([\d\s,]+[.,]?\d*)\s?[₽руб]",
            r"([\d\s,]+[.,]?\d*)\s?RUB",
            r"([\d\s,]+[.,]?\d*)\s?руб",
        ]

        for pattern in amount_patterns:
            matches = re.findall(pattern, text, re.IGNORECASE)
            if matches:
                try:
                    amount_str = matches[0].replace(",", ".").replace(" ", "")
                    amount = float(amount_str)
                    break
                except ValueError:
                    continue

        print(f"💰 Сумма: {amount or 'Не определена'}")

        # Извлекаем дату
        print("📅 Извлечение даты...")
        date_str = None
        date_patterns = [
            r"(\d{1,2}[./]\d{1,2}[./]\d{2,4})",
            r"(\d{4}-\d{2}-\d{2})",
            r"(\d{1,2}\s+\w+\s+\d{4})",
        ]

        for pattern in date_patterns:
            matches = re.findall(pattern, text)
            if matches:
                date_str = matches[0]
                break

        print(f"📅 Дата: {date_str or 'Не определена'}")

        # Извлекаем время
        print("🕐 Извлечение времени...")
        time_str = None
        time_patterns = [r"(\d{1,2}:\d{2}:\d{2})", r"(\d{1,2}:\d{2})"]

        for pattern in time_patterns:
            matches = re.findall(pattern, text)
            if matches:
                time_str = matches[0]
                break

        print(f"🕐 Время: {time_str or 'Не определено'}")

        # Определяем статус
        print("📋 Определение статуса...")
        status = None
        if "выполнен" in text.lower() or "успешно" in text.lower():
            status = "Перевод выполнен"
        elif "отклонен" in text.lower() or "ошибка" in text.lower():
            status = "Перевод отклонен"

        print(f"📋 Статус: {status or 'Не определен'}")

        # Создаем поля
        fields = {
            "issuer_bank": issuer,
            "amount": amount,
            "date_str": date_str,
            "time_str": time_str,
            "status_operation": status,
        }

        # Создаем простые признаки
        features = {
            "text_length": len(text),
            "has_amount": amount is not None,
            "has_date": date_str is not None,
            "has_time": time_str is not None,
            "has_status": status is not None,
        }

        # Простые вердикты
        verdicts = []
        if issuer:
            verdicts.append(f"Банк определен: {issuer}")
        if amount:
            verdicts.append(f"Сумма: {amount} руб.")
        if date_str:
            verdicts.append(f"Дата: {date_str}")

        print("✅ Обработка завершена успешно")
        return fields, metadata, features, verdicts

    except Exception as e:
        print(f"❌ Ошибка обработки PDF: {e}")
        return {}, {}, {}, []


def test_simple_processor():
    """Тестирование простого процессора"""
    print("🧪 ТЕСТИРОВАНИЕ ПРОСТОГО ПРОЦЕССОРА PDF")
    print("=" * 50)

    # Ищем PDF файл для тестирования
    uploads_dir = "uploads"
    if os.path.exists(uploads_dir):
        pdf_files = [f for f in os.listdir(uploads_dir) if f.endswith(".pdf")]
        if pdf_files:
            test_file = os.path.join(uploads_dir, pdf_files[0])
            print(f"📄 Тестируем файл: {test_file}")

            fields, metadata, features, verdicts = simple_extract_features_and_verdicts(
                test_file
            )

            print("\n📊 РЕЗУЛЬТАТЫ:")
            print(f"Поля: {fields}")
            print(f"Метаданные: {metadata}")
            print(f"Признаки: {features}")
            print(f"Вердикты: {verdicts}")
        else:
            print("❌ PDF файлы не найдены в uploads")
    else:
        print("❌ Папка uploads не найдена")


if __name__ == "__main__":
    test_simple_processor()
