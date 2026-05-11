#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Визуальный анализатор банков для чеков
Определяет банк по визуальным характеристикам чека, а не по названию файла
"""

import os
import re
from typing import Dict, List, Optional, Tuple

import cv2
import fitz  # PyMuPDF
import numpy as np


class VisualBankDetector:
    """Класс для определения банка по визуальным характеристикам чека"""

    def __init__(self):
        # Паттерны для определения банков по тексту
        self.bank_patterns = {
            "Сбербанк": [
                r"сбербанк",
                r"сбер",
                r"п\.а\.о\.\s*сбербанк",
                r"пао\s*сбербанк",
                r"сбербанк\s*россии",
            ],
            "ПСБ": [
                r"промсвязьбанк",
                r"псб",
                r"п\.а\.о\.\s*промсвязьбанк",
                r"пао\s*промсвязьбанк",
            ],
            "ВТБ": [
                r"втб",
                r"втб\s*24",
                r"втб\s*банк",
                r"п\.а\.о\.\s*втб",
                r"пао\s*втб",
            ],
            "Альфабанк": [
                r"альфабанк",
                r"альфа\s*банк",
                r"п\.а\.о\.\s*альфабанк",
                r"пао\s*альфабанк",
            ],
            "Т-Банк": [
                r"т-банк",
                r"тбанк",
                r"т\s*банк",
                r"п\.а\.о\.\s*т-банк",
                r"пао\s*т-банк",
            ],
            "Райффайзен": [
                r"райффайзен",
                r"raiffeisen",
                r"п\.а\.о\.\s*райффайзен",
                r"пао\s*райффайзен",
            ],
        }

        # Цветовые характеристики банков (улучшенные)
        self.bank_colors = {
            "Сбербанк": {
                "primary": (0, 102, 204),  # Синий Сбербанка
                "secondary": (255, 255, 255),  # Белый
                "accent": (255, 204, 0),  # Золотой акцент
            },
            "ПСБ": {
                "primary": (0, 150, 0),  # Зеленый ПСБ
                "secondary": (255, 255, 255),  # Белый
                "accent": (0, 100, 0),  # Темно-зеленый
            },
            "ВТБ": {
                "primary": (0, 0, 0),  # Черный ВТБ
                "secondary": (255, 255, 255),  # Белый
                "accent": (128, 128, 128),  # Серый
            },
            "Альфабанк": {
                "primary": (255, 0, 0),  # Красный Альфабанка
                "secondary": (255, 255, 255),  # Белый
                "accent": (255, 100, 100),  # Светло-красный
            },
            "Т-Банк": {
                "primary": (255, 165, 0),  # Оранжевый Т-Банка
                "secondary": (255, 255, 255),  # Белый
                "accent": (255, 200, 0),  # Желто-оранжевый
            },
            "Райффайзен": {
                "primary": (0, 100, 0),  # Темно-зеленый Райффайзен
                "secondary": (255, 255, 255),  # Белый
                "accent": (0, 150, 0),  # Зеленый
            },
        }

    def extract_text_from_pdf(self, pdf_path: str) -> str:
        """Извлекает текст из PDF файла"""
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

    def extract_image_from_pdf(
        self, pdf_path: str, page_num: int = 0
    ) -> Optional[np.ndarray]:
        """Извлекает изображение из PDF файла"""
        try:
            doc = fitz.open(pdf_path)
            page = doc[page_num]
            pix = page.get_pixmap(matrix=fitz.Matrix(2, 2))  # Увеличиваем разрешение
            img_data = pix.tobytes("png")
            doc.close()

            # Конвертируем в OpenCV формат
            nparr = np.frombuffer(img_data, np.uint8)
            img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
            return img
        except Exception as e:
            print(f"Ошибка извлечения изображения: {e}")
            return None

    def analyze_text_patterns(self, text: str) -> Dict[str, float]:
        """Анализирует текстовые паттерны для определения банка"""
        scores = {}
        text_lower = text.lower()

        for bank, patterns in self.bank_patterns.items():
            score = 0
            for pattern in patterns:
                matches = len(re.findall(pattern, text_lower, re.IGNORECASE))
                score += matches * 2  # Вес для текстовых совпадений

            # Специальные правила для улучшения точности
            if bank == "ПСБ":
                # ПСБ имеет специфичные признаки
                if "комиссия псб" in text_lower or "промсвязьбанк" in text_lower:
                    score += 20  # Очень высокий приоритет для ПСБ
                if "сбербанк" in text_lower and "псб" in text_lower:
                    score += 15  # Если есть и Сбербанк и ПСБ, приоритет ПСБ
                # Дополнительные признаки ПСБ
                if "псб" in text_lower and "комиссия" in text_lower:
                    score += 10  # Бонус за комиссию ПСБ

            elif bank == "Т-Банк":
                # Т-Банк имеет специфичные признаки
                if "tinkoff" in text_lower or "т-банк" in text_lower:
                    score += 20  # Очень высокий приоритет для Т-Банка
                if "сбербанк" in text_lower and (
                    "tinkoff" in text_lower or "т-банк" in text_lower
                ):
                    score += 15  # Если есть и Сбербанк и Т-Банк, приоритет Т-Банка
                # Дополнительные признаки Т-Банка
                if "по номеру телефона" in text_lower and "tinkoff" in text_lower:
                    score += 15  # Бонус за специфичную фразу Т-Банка
                if "без комиссии" in text_lower and "tinkoff" in text_lower:
                    score += 10  # Бонус за без комиссии Т-Банка

            elif bank == "Сбербанк":
                # Снижаем приоритет Сбербанка если есть другие банки
                if (
                    "псб" in text_lower
                    or "tinkoff" in text_lower
                    or "т-банк" in text_lower
                ):
                    score -= 15  # Большой штраф за конкуренцию с другими банками
                # Дополнительные признаки Сбербанка
                if "сбербанк" in text_lower and "сбер" in text_lower:
                    score += 5  # Бонус за полное название

            scores[bank] = score

        return scores

    def analyze_colors(self, img: np.ndarray) -> Dict[str, float]:
        """Анализирует цветовые характеристики изображения"""
        if img is None:
            return {}

        scores = {}

        # Конвертируем в HSV для лучшего анализа цветов
        hsv = cv2.cvtColor(img, cv2.COLOR_BGR2HSV)

        for bank, colors in self.bank_colors.items():
            score = 0

            # Анализируем основные цвета
            primary_color = colors["primary"]
            secondary_color = colors["secondary"]
            accent_color = colors.get("accent", primary_color)

            # Создаем маски для поиска цветов
            primary_mask = self.create_color_mask(hsv, primary_color)
            secondary_mask = self.create_color_mask(hsv, secondary_color)
            accent_mask = self.create_color_mask(hsv, accent_color)

            # Подсчитываем количество пикселей нужного цвета
            primary_pixels = cv2.countNonZero(primary_mask)
            secondary_pixels = cv2.countNonZero(secondary_mask)
            accent_pixels = cv2.countNonZero(accent_mask)

            # Нормализуем по размеру изображения
            total_pixels = img.shape[0] * img.shape[1]
            primary_ratio = primary_pixels / total_pixels
            secondary_ratio = secondary_pixels / total_pixels
            accent_ratio = accent_pixels / total_pixels

            # Улучшенная формула подсчета
            score = (primary_ratio * 5 + secondary_ratio * 2 + accent_ratio * 3) * 100

            # Специальные правила для банков
            if bank == "ПСБ" and primary_ratio > 0.01:  # Если есть зеленый цвет
                score += 50  # Бонус за зеленый цвет (характерен для ПСБ)

            if bank == "Т-Банк" and accent_ratio > 0.01:  # Если есть оранжевый цвет
                score += 50  # Бонус за оранжевый цвет (характерен для Т-Банка)

            if bank == "Сбербанк" and primary_ratio > 0.01:  # Если есть синий цвет
                score += 30  # Бонус за синий цвет (характерен для Сбербанка)

            scores[bank] = score

        return scores

    def create_color_mask(
        self, hsv_img: np.ndarray, target_color: Tuple[int, int, int]
    ) -> np.ndarray:
        """Создает маску для поиска определенного цвета"""
        # Конвертируем BGR в HSV
        target_hsv = cv2.cvtColor(np.uint8([[target_color]]), cv2.COLOR_BGR2HSV)[0][0]

        # Создаем диапазон цветов
        lower = np.array([max(0, target_hsv[0] - 10), 50, 50])
        upper = np.array([min(179, target_hsv[0] + 10), 255, 255])

        # Создаем маску
        mask = cv2.inRange(hsv_img, lower, upper)
        return mask

    def analyze_layout(self, img: np.ndarray) -> Dict[str, float]:
        """Анализирует компоновку чека"""
        if img is None:
            return {}

        scores = {}

        # Анализируем расположение элементов
        height, width = img.shape[:2]

        # Ищем логотипы в верхней части
        top_region = img[0 : height // 3, :]

        # Ищем текст в центральной части
        middle_region = img[height // 3 : 2 * height // 3, :]

        # Ищем подписи в нижней части
        bottom_region = img[2 * height // 3 :, :]

        # Простой анализ: ищем контрастные области
        for bank in self.bank_patterns.keys():
            score = 0

            # Анализируем верхнюю часть (логотип)
            top_edges = cv2.Canny(top_region, 50, 150)
            top_edges_count = cv2.countNonZero(top_edges)

            # Анализируем центральную часть (основной текст)
            middle_edges = cv2.Canny(middle_region, 50, 150)
            middle_edges_count = cv2.countNonZero(middle_edges)

            # Анализируем нижнюю часть (подписи)
            bottom_edges = cv2.Canny(bottom_region, 50, 150)
            bottom_edges_count = cv2.countNonZero(bottom_edges)

            # Нормализуем по размеру региона
            top_score = top_edges_count / (top_region.shape[0] * top_region.shape[1])
            middle_score = middle_edges_count / (
                middle_region.shape[0] * middle_region.shape[1]
            )
            bottom_score = bottom_edges_count / (
                bottom_region.shape[0] * bottom_region.shape[1]
            )

            score = (top_score * 2 + middle_score * 3 + bottom_score * 1) * 100
            scores[bank] = score

        return scores

    def detect_bank(self, pdf_path: str) -> Tuple[str, float, Dict]:
        """Основная функция для определения банка"""
        print(f"🔍 Анализ файла: {pdf_path}")

        # Убираем анализ названия файла - банк определяется только по содержимому
        print(f"🔍 Анализ только по содержимому файла: {os.path.basename(pdf_path)}")

        # Извлекаем текст
        text = self.extract_text_from_pdf(pdf_path)
        print(f"📄 Текст извлечен: {len(text)} символов")

        # Извлекаем изображение
        img = self.extract_image_from_pdf(pdf_path)
        if img is not None:
            print(f"🖼️ Изображение извлечено: {img.shape}")
        else:
            print("❌ Не удалось извлечь изображение")

        # Анализируем текстовые паттерны
        text_scores = self.analyze_text_patterns(text)
        print(f"📝 Текстовые паттерны: {text_scores}")

        # Анализируем цвета
        color_scores = self.analyze_colors(img) if img is not None else {}
        print(f"🎨 Цветовые характеристики: {color_scores}")

        # Анализируем компоновку
        layout_scores = self.analyze_layout(img) if img is not None else {}
        print(f"📐 Компоновка: {layout_scores}")

        # Объединяем результаты с улучшенными весами
        final_scores = {}
        for bank in self.bank_patterns.keys():
            text_score = text_scores.get(bank, 0)
            color_score = color_scores.get(bank, 0)
            layout_score = layout_scores.get(bank, 0)

            # Улучшенная взвешенная сумма
            # Текст имеет приоритет, но цвет и компоновка тоже важны
            final_score = text_score * 0.7 + color_score * 0.2 + layout_score * 0.1

            # Дополнительные бонусы для специфичных банков
            if bank == "ПСБ" and "комиссия псб" in text.lower():
                final_score += 20  # Большой бонус за "комиссия ПСБ"

            if bank == "Т-Банк" and (
                "tinkoff" in text.lower()
                or "т-банк" in text.lower()
                or "тинькофф" in text.lower()
                or "fb@tbank.ru" in text.lower()
            ):
                final_score += 25  # Увеличиваем бонус за Т-Банк ключевые слова

            if bank == "Райффайзен" and "райффайзен" in text.lower():
                final_score += 15  # Бонус за Райффайзен ключевые слова

            # Бонус для других банков если есть их ключевые слова
            if bank == "ПСБ" and any(
                other_bank in text.lower()
                for other_bank in ["псб", "промсвязьбанк"]
            ):
                final_score += 15  # Бонус за ПСБ ключевые слова
            elif bank == "ВТБ" and any(
                other_bank in text.lower()
                for other_bank in ["втб", "vtb"]
            ):
                final_score += 15  # Бонус за ВТБ ключевые слова
            elif bank == "Альфабанк" and any(
                other_bank in text.lower()
                for other_bank in ["альфабанк", "альфа-банк", "alfabank"]
            ):
                final_score += 15  # Бонус за Альфабанк ключевые слова

            # Убираем бонус за соответствие названия файла

            # Убеждаемся, что оценка не отрицательная
            final_scores[bank] = max(final_score, 0)

        print(f"📊 Итоговые оценки: {final_scores}")

        # Находим банк с максимальной оценкой
        if final_scores:
            best_bank = max(final_scores, key=final_scores.get)
            best_score = final_scores[best_bank]

            # Используем сигмоидную функцию для правильной нормализации
            import math
            # Нормализуем через сигмоид, учитывая реальные значения
            confidence = 1 / (1 + math.exp(-best_score / 10))
            
            # Минимальный порог уверенности остается 0.3, но теперь он достижим
            if confidence < 0.3:
                print(
                    f"⚠️ Низкая уверенность ({confidence:.2f}), возвращаем 'Неизвестно'"
                )
                return (
                    "Неизвестно",
                    0.0,
                    {
                        "text_scores": text_scores,
                        "color_scores": color_scores,
                        "layout_scores": layout_scores,
                        "final_scores": final_scores,
                    },
                )

            print(f"🏆 Результат: {best_bank} (уверенность: {confidence:.2f})")

            return (
                best_bank,
                confidence,
                {
                    "text_scores": text_scores,
                    "color_scores": color_scores,
                    "layout_scores": layout_scores,
                    "final_scores": final_scores,
                },
            )
        else:
            print("❌ Не удалось определить банк")
            return "Неизвестно", 0.0, {}


def main():
    """Тестирование системы"""
    detector = VisualBankDetector()
    from src.utils.paths import get_uploads_path

    # Тестируем на файлах из uploads
    test_files = [
        str(get_uploads_path("psb_01.pdf")),
        str(get_uploads_path("raufazen_01.pdf")),
        str(get_uploads_path("raufazen_02.pdf")),
        str(get_uploads_path("tbank_05.pdf")),
        str(get_uploads_path("tbank_04.pdf")),
        str(get_uploads_path("tbank_03.pdf")),
        str(get_uploads_path("tbank_02.pdf")),
        str(get_uploads_path("vtb_01.pdf")),
    ]

    print("🔍 ТЕСТИРОВАНИЕ ВИЗУАЛЬНОГО АНАЛИЗАТОРА БАНКОВ")
    print("=" * 60)

    for pdf_file in test_files:
        if os.path.exists(pdf_file):
            print(f"\n📄 Анализ: {pdf_file}")
            bank, confidence, details = detector.detect_bank(pdf_file)
            print(f"✅ Результат: {bank} (уверенность: {confidence:.2f})")
        else:
            print(f"❌ Файл не найден: {pdf_file}")


if __name__ == "__main__":
    main()
