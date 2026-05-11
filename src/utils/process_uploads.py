#!/usr/bin/env python3
"""
Скрипт для обработки всех чеков из папки uploads
Автоматически анализирует PDF файлы и добавляет их в базу данных
"""

import io
import json
import os
import sqlite3
import sys
from datetime import datetime

import fitz  # PyMuPDF
import pytesseract
from PIL import Image


def get_conn():
    """Подключение к базе данных"""
    return sqlite3.connect("checks.db")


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


def extract_images_from_pdf(pdf_path):
    """Извлекает изображения из PDF для OCR"""
    try:
        doc = fitz.open(pdf_path)
        images = []
        for page_num in range(len(doc)):
            page = doc[page_num]
            image_list = page.get_images()
            for img_index, img in enumerate(image_list):
                xref = img[0]
                pix = fitz.Pixmap(doc, xref)
                if pix.n - pix.alpha < 4:  # GRAY or RGB
                    img_data = pix.tobytes("png")
                    images.append(img_data)
                pix = None
        doc.close()
        return images
    except Exception as e:
        print(f"Ошибка извлечения изображений из {pdf_path}: {e}")
        return []


def ocr_image(img_data):
    """Выполняет OCR на изображении"""
    try:
        image = Image.open(io.BytesIO(img_data))
        text = pytesseract.image_to_string(image, lang="rus+eng")
        return text
    except Exception as e:
        print(f"Ошибка OCR: {e}")
        return ""


def analyze_check_features(text):
    """Анализирует признаки чека"""
    features = {
        "has_bank": 0,
        "has_amount": 0,
        "has_date": 0,
        "has_time": 0,
        "has_producer": 0,
        "risk_score": 0.0,
    }

    # Проверяем наличие банка
    banks = ["сбербанк", "втб", "альфабанк", "псб", "райффайзен", "т-банк", "ozon"]
    for bank in banks:
        if bank.lower() in text.lower():
            features["has_bank"] = 1
            break

    # Проверяем наличие суммы
    import re

    amount_patterns = [
        r"\d+[.,]\d{2}\s*руб",
        r"\d+[.,]\d{2}\s*₽",
        r"сумма[:\s]*\d+",
        r"итого[:\s]*\d+",
    ]
    for pattern in amount_patterns:
        if re.search(pattern, text, re.IGNORECASE):
            features["has_amount"] = 1
            break

    # Проверяем наличие даты
    date_patterns = [
        r"\d{1,2}[./]\d{1,2}[./]\d{2,4}",
        r"\d{1,2}\s+(янв|фев|мар|апр|май|июн|июл|авг|сен|окт|ноя|дек)",
        r"\d{4}-\d{2}-\d{2}",
    ]
    for pattern in date_patterns:
        if re.search(pattern, text, re.IGNORECASE):
            features["has_date"] = 1
            break

    # Проверяем наличие времени
    time_patterns = [r"\d{1,2}:\d{2}", r"\d{1,2}:\d{2}:\d{2}"]
    for pattern in time_patterns:
        if re.search(pattern, text):
            features["has_time"] = 1
            break

    # Проверяем наличие производителя/магазина
    producer_keywords = [
        "магазин",
        "супермаркет",
        "аптека",
        "кафе",
        "ресторан",
        "ozon",
        "wildberries",
    ]
    for keyword in producer_keywords:
        if keyword.lower() in text.lower():
            features["has_producer"] = 1
            break

    # Вычисляем риск-скор
    risk_factors = 0
    if features["has_bank"] == 0:
        risk_factors += 1
    if features["has_amount"] == 0:
        risk_factors += 1
    if features["has_date"] == 0:
        risk_factors += 1
    if features["has_time"] == 0:
        risk_factors += 1

    features["risk_score"] = risk_factors / 4.0

    return features


def determine_bank_from_filename(filename):
    """Определяет банк по имени файла"""
    filename_lower = filename.lower()
    if "sber" in filename_lower:
        return "Сбербанк"
    elif "vtb" in filename_lower:
        return "ВТБ"
    elif "alfa" in filename_lower:
        return "Альфабанк"
    elif "psb" in filename_lower:
        return "ПСБ"
    elif "raufazen" in filename_lower or "raiffeisen" in filename_lower:
        return "Райффайзен"
    elif "tbank" in filename_lower or "t-bank" in filename_lower:
        return "Т-Банк"
    elif "ozon" in filename_lower:
        return "Ozon"
    else:
        return "Неизвестно"


def process_uploaded_checks():
    """Обрабатывает все чеки из папки uploads"""
    uploads_dir = "uploads"
    if not os.path.exists(uploads_dir):
        print(f"❌ Папка {uploads_dir} не найдена")
        return

    pdf_files = [f for f in os.listdir(uploads_dir) if f.endswith(".pdf")]
    print(f"📊 Найдено {len(pdf_files)} PDF файлов в папке uploads")

    conn = get_conn()
    cur = conn.cursor()

    processed_count = 0
    skipped_count = 0

    for pdf_file in pdf_files:
        pdf_path = os.path.join(uploads_dir, pdf_file)
        print(f"🔄 Обрабатываем: {pdf_file}")

        try:
            # Проверяем, есть ли уже этот файл в базе
            cur.execute("SELECT id FROM checks WHERE filename = ?", (pdf_file,))
            if cur.fetchone():
                print(f"⏭️ Пропускаем {pdf_file} - уже в базе")
                skipped_count += 1
                continue

            # Извлекаем текст
            text = extract_text_from_pdf(pdf_path)
            if not text.strip():
                # Если текст пустой, пробуем OCR
                images = extract_images_from_pdf(pdf_path)
                for img_data in images:
                    ocr_text = ocr_image(img_data)
                    text += ocr_text + "\n"

            if not text.strip():
                print(f"⚠️ Не удалось извлечь текст из {pdf_file}")
                continue

            # Анализируем признаки
            features = analyze_check_features(text)

            # Определяем банк
            bank = determine_bank_from_filename(pdf_file)

            # Извлекаем дату и время (упрощенно)
            import re

            date_match = re.search(r"(\d{1,2}[./]\d{1,2}[./]\d{2,4})", text)
            time_match = re.search(r"(\d{1,2}:\d{2})", text)

            date_str = date_match.group(1) if date_match else None
            time_str = time_match.group(1) if time_match else None

            # Вставляем в базу данных
            cur.execute(
                """
                INSERT INTO checks (
                    filename, text_content, issuer_bank, 
                    date_str, time_str, features_json, 
                    status_operation, label, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
                (
                    pdf_file,
                    text[:1000],  # Ограничиваем размер текста
                    bank,
                    date_str,
                    time_str,
                    json.dumps(features),
                    "Успешно",
                    "Original",  # По умолчанию считаем оригинальными
                    datetime.now().isoformat(),
                ),
            )

            processed_count += 1
            print(f"✅ Обработан: {pdf_file} (банк: {bank})")

        except Exception as e:
            print(f"❌ Ошибка обработки {pdf_file}: {e}")
            continue

    conn.commit()
    conn.close()

    print(f"\n🎉 Обработка завершена!")
    print(f"✅ Обработано: {processed_count} чеков")
    print(f"⏭️ Пропущено: {skipped_count} чеков")
    print(f"📊 Всего в базе: {processed_count + skipped_count} чеков")


if __name__ == "__main__":
    print("🚀 ОБРАБОТКА ЧЕКОВ ИЗ ПАПКИ UPLOADS")
    print("=" * 50)
    process_uploaded_checks()
