#!/usr/bin/env python3
"""
Извлечение суммы операции из чеков
"""

import os
import re
import sqlite3

import fitz  # PyMuPDF

from src.db import get_conn


def extract_text_from_pdf(pdf_path):
    """Извлекает текст из PDF файла"""
    try:
        doc = fitz.open(pdf_path)
        text = ""
        for page in doc:
            text += page.get_text()
        doc.close()
        return text
    except Exception as e:
        print(f"Ошибка извлечения текста из {pdf_path}: {e}")
        return ""


def extract_amount_from_text(text):
    """Извлекает сумму из текста чека"""
    if not text:
        return None

    # Паттерны для поиска суммы
    amount_patterns = [
        r"(\d{1,3}(?:\s\d{3})*(?:,\d{2})?)\s*руб",
        r"(\d{1,3}(?:\s\d{3})*(?:\.\d{2})?)\s*руб",
        r"(\d{1,3}(?:\s\d{3})*(?:,\d{2})?)\s*₽",
        r"(\d{1,3}(?:\s\d{3})*(?:\.\d{2})?)\s*₽",
        r"сумма[:\s]*(\d{1,3}(?:\s\d{3})*(?:,\d{2})?)",
        r"итого[:\s]*(\d{1,3}(?:\s\d{3})*(?:,\d{2})?)",
        r"к\s*оплате[:\s]*(\d{1,3}(?:\s\d{3})*(?:,\d{2})?)",
        r"(\d{1,3}(?:\s\d{3})*(?:,\d{2})?)\s*р\.",
        r"(\d{1,3}(?:\s\d{3})*(?:\.\d{2})?)\s*р\.",
    ]

    for pattern in amount_patterns:
        matches = re.findall(pattern, text, re.IGNORECASE)
        if matches:
            # Берем первое найденное значение
            amount_str = matches[0]
            # Убираем пробелы и заменяем запятую на точку
            amount_str = amount_str.replace(" ", "").replace(",", ".")
            try:
                amount = float(amount_str)
                if amount > 0:  # Сумма должна быть положительной
                    return amount
            except ValueError:
                continue

    return None


def extract_status_from_text(text):
    """Извлекает статус операции из текста чека"""
    if not text:
        return None

    # Паттерны для поиска статуса с контекстом
    status_patterns = [
        r"перевод\s+([а-яё\s]+?)(?:\n|$|сумма|операция)",
        r"операция\s+([а-яё\s]+?)(?:\n|$|сумма|перевод)",
        r"статус[:\s]*([а-яё\s]+?)(?:\n|$|сумма|операция)",
        r"([а-яё]+)\s+выполнен",
        r"([а-яё]+)\s+успешно",
        r"([а-яё]+)\s+отклонен",
    ]

    for pattern in status_patterns:
        matches = re.findall(pattern, text, re.IGNORECASE)
        if matches:
            status = matches[0].strip()
            if status and len(status) > 2:  # Статус должен быть не пустым
                # Очищаем от лишних слов
                status = status.replace("сумма", "").replace("перевода", "").strip()

                # Формируем полный статус
                if "выполнен" in status.lower():
                    return f"Перевод {status}"
                elif "успешно" in status.lower():
                    return f"Перевод {status}"
                elif status.lower() in ["успешно", "выполнен", "отклонен"]:
                    return f"Перевод {status}"
                else:
                    return status

    return None


def process_all_checks():
    """Обрабатывает все чеки и извлекает сумму и статус"""
    uploads_dir = "uploads"

    if not os.path.exists(uploads_dir):
        print(f"❌ Папка {uploads_dir} не найдена")
        return

    conn = get_conn()
    cur = conn.cursor()

    # Получаем все чеки
    cur.execute("SELECT id, filename FROM checks")
    checks = cur.fetchall()

    print(f"📊 Найдено {len(checks)} чеков для обработки")

    for check_id, filename in checks:
        pdf_path = os.path.join(uploads_dir, filename)

        if not os.path.exists(pdf_path):
            print(f"⚠️ Файл {filename} не найден")
            continue

        print(f"🔄 Обрабатываем: {filename}")

        try:
            # Извлекаем текст
            text = extract_text_from_pdf(pdf_path)

            # Извлекаем сумму
            amount = extract_amount_from_text(text)

            # Извлекаем статус
            status = extract_status_from_text(text)

            # Обновляем базу данных
            cur.execute(
                """
                UPDATE checks 
                SET extracted_text = ?, 
                    amount = ?,
                    status_operation = COALESCE(?, status_operation)
                WHERE id = ?
            """,
                (text, amount, status, check_id),
            )

            print(f"✅ {filename}: сумма={amount}, статус={status}")

        except Exception as e:
            print(f"❌ Ошибка обработки {filename}: {e}")
            continue

    conn.commit()
    conn.close()

    print("🎉 Обработка завершена!")


if __name__ == "__main__":
    print("🎯 ИЗВЛЕЧЕНИЕ СУММЫ И СТАТУСА ИЗ ЧЕКОВ")
    print("=" * 50)
    process_all_checks()
