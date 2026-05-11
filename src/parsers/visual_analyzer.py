#!/usr/bin/env python3
"""
Система визуального анализа чеков
Определяет банк по внешнему виду чека, а не по названию файла
"""

import json
import os
import sqlite3
from datetime import datetime

import cv2
import fitz  # PyMuPDF
import numpy as np
import pytesseract
from PIL import Image


class CheckVisualAnalyzer:
    """Анализатор внешнего вида чеков"""

    def __init__(self):
        # Шаблоны банков для сравнения
        self.bank_templates = {
            "Сбербанк": {
                "colors": [(0, 100, 200), (0, 150, 255)],  # Синие цвета
                "logo_patterns": ["сбербанк", "sberbank", "сбер"],
                "layout_features": ["зеленый", "зелёный", "зеленоватый"],
                "font_characteristics": "bold",
            },
            "ВТБ": {
                "colors": [(0, 0, 0), (50, 50, 50)],  # Черные цвета
                "logo_patterns": ["втб", "vtb", "втб24"],
                "layout_features": ["черный", "темный"],
                "font_characteristics": "modern",
            },
            "Альфабанк": {
                "colors": [(255, 0, 0), (200, 0, 0)],  # Красные цвета
                "logo_patterns": ["альфа", "alfa", "альфабанк"],
                "layout_features": ["красный", "красноватый"],
                "font_characteristics": "italic",
            },
            "ПСБ": {
                "colors": [(0, 100, 0), (0, 150, 0)],  # Зеленые цвета
                "logo_patterns": ["псб", "psb", "промсвязьбанк"],
                "layout_features": ["зеленый", "зелёный"],
                "font_characteristics": "regular",
            },
            "Райффайзен": {
                "colors": [(255, 255, 0), (200, 200, 0)],  # Желтые цвета
                "logo_patterns": ["райффайзен", "raiffeisen", "райф"],
                "layout_features": ["желтый", "золотой"],
                "font_characteristics": "elegant",
            },
            "Т-Банк": {
                "colors": [(128, 0, 128), (100, 0, 100)],  # Фиолетовые цвета
                "logo_patterns": ["т-банк", "t-bank", "тбанк"],
                "layout_features": ["фиолетовый", "пурпурный"],
                "font_characteristics": "futuristic",
            },
            "Ozon": {
                "colors": [(255, 165, 0), (255, 140, 0)],  # Оранжевые цвета
                "logo_patterns": ["ozon", "озон", "ozon.ru"],
                "layout_features": ["оранжевый", "оранжеватый"],
                "font_characteristics": "rounded",
            },
        }

    def extract_image_from_pdf(self, pdf_path):
        """Извлекает изображение из PDF"""
        try:
            doc = fitz.open(pdf_path)
            page = doc[0]  # Берем первую страницу

            # Конвертируем в изображение с высоким разрешением
            mat = fitz.Matrix(2.0, 2.0)  # Увеличиваем в 2 раза для лучшего качества
            pix = page.get_pixmap(matrix=mat)
            img_data = pix.tobytes("png")

            doc.close()
            return img_data
        except Exception as e:
            print(f"Ошибка извлечения изображения из {pdf_path}: {e}")
            return None

    def analyze_colors(self, image):
        """Анализирует цветовую схему чека"""
        # Конвертируем в HSV для лучшего анализа цветов
        hsv = cv2.cvtColor(image, cv2.COLOR_BGR2HSV)

        # Находим доминирующие цвета
        pixels = hsv.reshape(-1, 3)

        # Анализируем основные цвета
        color_analysis = {
            "blue_dominance": 0,
            "red_dominance": 0,
            "green_dominance": 0,
            "yellow_dominance": 0,
            "purple_dominance": 0,
            "orange_dominance": 0,
        }

        for pixel in pixels:
            h, s, v = pixel
            if s > 50 and v > 50:  # Только насыщенные цвета
                if 100 <= h <= 130:  # Синий
                    color_analysis["blue_dominance"] += 1
                elif 0 <= h <= 10 or 170 <= h <= 180:  # Красный
                    color_analysis["red_dominance"] += 1
                elif 40 <= h <= 80:  # Зеленый
                    color_analysis["green_dominance"] += 1
                elif 20 <= h <= 40:  # Желтый
                    color_analysis["yellow_dominance"] += 1
                elif 130 <= h <= 170:  # Фиолетовый
                    color_analysis["purple_dominance"] += 1
                elif 10 <= h <= 20:  # Оранжевый
                    color_analysis["orange_dominance"] += 1

        # Нормализуем значения
        total_pixels = len(pixels)
        for color in color_analysis:
            color_analysis[color] = color_analysis[color] / total_pixels

        return color_analysis

    def extract_text_features(self, image):
        """Извлекает текстовые особенности чека"""
        try:
            # OCR для извлечения текста
            text = pytesseract.image_to_string(image, lang="rus+eng")
            text_lower = text.lower()

            features = {
                "has_bank_name": False,
                "has_amount": False,
                "has_date": False,
                "has_time": False,
                "has_cashier": False,
                "has_receipt_number": False,
                "text_length": len(text),
                "word_count": len(text.split()),
            }

            # Проверяем наличие ключевых элементов
            bank_keywords = [
                "банк",
                "bank",
                "сбер",
                "втб",
                "альфа",
                "псб",
                "райффайзен",
                "т-банк",
                "ozon",
            ]
            for keyword in bank_keywords:
                if keyword in text_lower:
                    features["has_bank_name"] = True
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
                    features["has_amount"] = True
                    break

            # Проверяем наличие даты
            date_patterns = [
                r"\d{1,2}[./]\d{1,2}[./]\d{2,4}",
                r"\d{1,2}\s+(янв|фев|мар|апр|май|июн|июл|авг|сен|окт|ноя|дек)",
                r"\d{4}-\d{2}-\d{2}",
            ]
            for pattern in date_patterns:
                if re.search(pattern, text, re.IGNORECASE):
                    features["has_date"] = True
                    break

            # Проверяем наличие времени
            time_patterns = [r"\d{1,2}:\d{2}", r"\d{1,2}:\d{2}:\d{2}"]
            for pattern in time_patterns:
                if re.search(pattern, text):
                    features["has_time"] = True
                    break

            # Проверяем наличие кассира
            cashier_keywords = ["кассир", "cashier", "оператор", "operator"]
            for keyword in cashier_keywords:
                if keyword in text_lower:
                    features["has_cashier"] = True
                    break

            # Проверяем наличие номера чека
            receipt_patterns = [
                r"чек[:\s]*\d+",
                r"receipt[:\s]*\d+",
                r"документ[:\s]*\d+",
            ]
            for pattern in receipt_patterns:
                if re.search(pattern, text, re.IGNORECASE):
                    features["has_receipt_number"] = True
                    break

            return features, text

        except Exception as e:
            print(f"Ошибка OCR: {e}")
            return {}, ""

    def analyze_layout(self, image):
        """Анализирует макет чека"""
        # Конвертируем в оттенки серого
        gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)

        # Находим контуры
        edges = cv2.Canny(gray, 50, 150)
        contours, _ = cv2.findContours(
            edges, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE
        )

        layout_features = {
            "text_blocks": len(contours),
            "image_width": image.shape[1],
            "image_height": image.shape[0],
            "aspect_ratio": image.shape[1] / image.shape[0],
            "text_density": 0,
        }

        # Анализируем плотность текста
        text_pixels = np.sum(gray < 200)  # Пиксели, которые могут быть текстом
        total_pixels = gray.shape[0] * gray.shape[1]
        layout_features["text_density"] = text_pixels / total_pixels

        return layout_features

    def predict_bank(self, pdf_path):
        """Предсказывает банк на основе визуального анализа"""
        print(f"🔍 Анализируем визуальные особенности: {pdf_path}")

        # Извлекаем изображение
        img_data = self.extract_image_from_pdf(pdf_path)
        if img_data is None:
            return "Неизвестно", 0.0, {}

        # Конвертируем в OpenCV формат
        nparr = np.frombuffer(img_data, np.uint8)
        image = cv2.imdecode(nparr, cv2.IMREAD_COLOR)

        # Анализируем различные аспекты
        color_analysis = self.analyze_colors(image)
        text_features, extracted_text = self.extract_text_features(image)
        layout_features = self.analyze_layout(image)

        # Объединяем все признаки
        all_features = {**color_analysis, **text_features, **layout_features}

        # Сравниваем с шаблонами банков
        bank_scores = {}

        for bank_name, template in self.bank_templates.items():
            score = 0.0
            confidence_factors = []

            # 1. Анализ цветовой схемы
            color_score = 0
            if bank_name == "Сбербанк" and color_analysis["blue_dominance"] > 0.1:
                color_score = color_analysis["blue_dominance"] * 2
            elif bank_name == "ВТБ" and color_analysis["red_dominance"] > 0.05:
                color_score = color_analysis["red_dominance"] * 2
            elif bank_name == "Альфабанк" and color_analysis["red_dominance"] > 0.1:
                color_score = color_analysis["red_dominance"] * 2
            elif bank_name == "ПСБ" and color_analysis["green_dominance"] > 0.1:
                color_score = color_analysis["green_dominance"] * 2
            elif bank_name == "Райффайзен" and color_analysis["yellow_dominance"] > 0.1:
                color_score = color_analysis["yellow_dominance"] * 2
            elif bank_name == "Т-Банк" and color_analysis["purple_dominance"] > 0.1:
                color_score = color_analysis["purple_dominance"] * 2
            elif bank_name == "Ozon" and color_analysis["orange_dominance"] > 0.1:
                color_score = color_analysis["orange_dominance"] * 2

            score += color_score * 0.3
            confidence_factors.append(f"Цвет: {color_score:.2f}")

            # 2. Анализ текстовых особенностей
            text_score = 0
            for pattern in template["logo_patterns"]:
                if pattern in extracted_text.lower():
                    text_score += 0.5
                    confidence_factors.append(f"Текст: {pattern}")

            score += text_score * 0.4

            # 3. Анализ макета
            layout_score = 0
            if text_features["has_bank_name"]:
                layout_score = 0.3
            if text_features["has_amount"]:
                layout_score += 0.2
            if text_features["has_date"]:
                layout_score += 0.2
            if text_features["has_time"]:
                layout_score += 0.1
            if text_features["has_cashier"]:
                layout_score += 0.1
            if text_features["has_receipt_number"]:
                layout_score += 0.1

            score += layout_score * 0.3
            confidence_factors.append(f"Макет: {layout_score:.2f}")

            bank_scores[bank_name] = {
                "score": score,
                "confidence": min(score, 1.0),
                "factors": confidence_factors,
            }

        # Находим банк с наибольшим скором
        best_bank = max(bank_scores.items(), key=lambda x: x[1]["score"])
        predicted_bank = best_bank[0]
        confidence = best_bank[1]["confidence"]

        print(
            f"🎯 Предсказанный банк: {predicted_bank} (уверенность: {confidence:.2f})"
        )
        print(f"📊 Факторы: {', '.join(best_bank[1]['factors'])}")

        return predicted_bank, confidence, all_features


def analyze_all_checks():
    """Анализирует все чеки в папке uploads"""
    analyzer = CheckVisualAnalyzer()
    uploads_dir = "uploads"

    if not os.path.exists(uploads_dir):
        print(f"❌ Папка {uploads_dir} не найдена")
        return

    pdf_files = [f for f in os.listdir(uploads_dir) if f.endswith(".pdf")]
    print(f"📊 Найдено {len(pdf_files)} PDF файлов для анализа")

    conn = sqlite3.connect("checks.db")
    cur = conn.cursor()

    results = []

    for pdf_file in pdf_files:
        pdf_path = os.path.join(uploads_dir, pdf_file)
        print(f"\n🔄 Анализируем: {pdf_file}")

        try:
            # Визуальный анализ
            predicted_bank, confidence, features = analyzer.predict_bank(pdf_path)

            # Обновляем базу данных
            cur.execute(
                """
                UPDATE checks 
                SET issuer_bank = ?, 
                    visual_analysis_json = ?,
                    confidence_score = ?
                WHERE filename = ?
            """,
                (predicted_bank, json.dumps(features), confidence, pdf_file),
            )

            results.append(
                {
                    "file": pdf_file,
                    "predicted_bank": predicted_bank,
                    "confidence": confidence,
                }
            )

            print(f"✅ Обновлен в базе: {predicted_bank} ({confidence:.2f})")

        except Exception as e:
            print(f"❌ Ошибка анализа {pdf_file}: {e}")
            continue

    conn.commit()
    conn.close()

    print(f"\n🎉 Визуальный анализ завершен!")
    print(f"📊 Обработано: {len(results)} чеков")

    # Показываем результаты
    for result in results:
        print(
            f"📄 {result['file']}: {result['predicted_bank']} ({result['confidence']:.2f})"
        )


if __name__ == "__main__":
    print("🎯 ВИЗУАЛЬНЫЙ АНАЛИЗ ЧЕКОВ")
    print("=" * 50)
    analyze_all_checks()
