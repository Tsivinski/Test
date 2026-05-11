"""
Adaptive Learning Manager for Bank Characteristics
Learns from manual labeling to improve fraud detection
"""

import json
import os
from datetime import datetime
from typing import Dict, List, Optional


class AdaptiveLearningManager:
    """Manages adaptive learning from manual labeling"""

    def __init__(self, templates_dir="templates/banks"):
        self.templates_dir = templates_dir

    def learn_from_manual_labeling(
        self, check_id: int, bank: str, characteristics: Dict, label: str
    ):
        """
        Обучается на ручной разметке - обновляет эталоны банка

        Args:
            check_id: ID чека
            bank: Название банка
            characteristics: Извлеченные характеристики
            label: Метка (должна быть "Оригинальный")
        """
        if label != "Оригинальный":
            return  # Обучаемся только на оригинальных чеках

        learned_file = os.path.join(
            self.templates_dir, bank, "learned_characteristics.json"
        )

        # Загружаем текущие данные
        if os.path.exists(learned_file):
            with open(learned_file, "r", encoding="utf-8") as f:
                learned = json.load(f)
        else:
            learned = self._init_learned_structure(bank)

        # Обновляем producer
        producer = characteristics.get("producer")
        if producer:
            self._update_learned_list(
                learned["learned_producers"], producer, "producer"
            )

        # Обновляем fonts
        fonts = characteristics.get("fonts", [])
        for font in fonts:
            self._update_learned_list(learned["learned_fonts"], font, "font")

        # Обновляем colors
        colors = characteristics.get("colors")
        if colors:
            self._update_color_scheme(learned["learned_colors"], colors)

        # Обновляем quality ranges
        ocr_conf = characteristics.get("ocr_confidence")
        if ocr_conf:
            learned["quality_ranges"]["ocr_confidence_min"] = min(
                learned["quality_ranges"].get("ocr_confidence_min", 1.0),
                ocr_conf * 0.9,  # Allow 10% tolerance
            )

        learned["last_updated"] = datetime.now().isoformat()

        # Сохраняем
        os.makedirs(os.path.dirname(learned_file), exist_ok=True)
        with open(learned_file, "w", encoding="utf-8") as f:
            json.dump(learned, f, ensure_ascii=False, indent=2)

        print(f"✅ Система обучилась на чеке #{check_id} для банка {bank}")

    def is_known_producer(self, producer: str, bank: str) -> bool:
        """Проверяет, является ли producer известным для банка"""
        learned = self._load_learned_data(bank)
        if not learned:
            return False

        for item in learned.get("learned_producers", []):
            if item["producer"] == producer:
                return True
        return False

    def is_known_font(self, font: str, bank: str) -> bool:
        """Проверяет, является ли шрифт известным для банка"""
        learned = self._load_learned_data(bank)
        if not learned:
            return False

        for item in learned.get("learned_fonts", []):
            if item["font"] == font or font in item.get("variations", []):
                return True
        return False

    def is_known_color_scheme(self, colors: Dict, bank: str) -> bool:
        """Проверяет, является ли цветовая схема известной для банка"""
        learned = self._load_learned_data(bank)
        if not learned:
            return False

        for scheme in learned.get("learned_colors", []):
            if self._colors_similar(colors, scheme["primary_colors"]):
                return True
        return False

    def _load_learned_data(self, bank: str) -> Optional[Dict]:
        """Загружает данные обучения для банка"""
        learned_file = os.path.join(
            self.templates_dir, bank, "learned_characteristics.json"
        )

        if not os.path.exists(learned_file):
            return None

        try:
            with open(learned_file, "r", encoding="utf-8") as f:
                return json.load(f)
        except (json.JSONDecodeError, FileNotFoundError):
            return None

    def _init_learned_structure(self, bank: str) -> Dict:
        """Инициализирует структуру данных обучения"""
        return {
            "bank_name": bank,
            "learned_producers": [],
            "learned_fonts": [],
            "learned_colors": [],
            "quality_ranges": {"ocr_confidence_min": 1.0, "image_quality_min": 1.0},
            "last_updated": datetime.now().isoformat(),
        }

    def _update_learned_list(self, learned_list: List[Dict], value: str, key: str):
        """Обновляет список изученных значений"""
        for item in learned_list:
            if item[key] == value:
                item["count"] += 1
                item["last_confirmed"] = datetime.now().isoformat()
                item["confidence"] = min(
                    0.95, item["confidence"] + 0.05
                )  # Increase confidence
                return

        # Добавляем новое значение
        learned_list.append(
            {
                key: value,
                "count": 1,
                "last_confirmed": datetime.now().isoformat(),
                "confidence": 0.8,  # Initial confidence
            }
        )

    def _update_color_scheme(self, learned_colors: List[Dict], colors: Dict):
        """Обновляет изученные цветовые схемы"""
        primary_colors = list(colors.values())[:3]  # Take first 3 colors

        for scheme in learned_colors:
            if self._colors_similar(colors, scheme["primary_colors"]):
                scheme["count"] += 1
                scheme["last_confirmed"] = datetime.now().isoformat()
                return

        # Добавляем новую схему
        learned_colors.append(
            {
                "scheme_id": f"scheme_{len(learned_colors) + 1}",
                "primary_colors": primary_colors,
                "count": 1,
                "last_confirmed": datetime.now().isoformat(),
            }
        )

    def _colors_similar(
        self, colors1: Dict, colors2: List[str], threshold: float = 0.8
    ) -> bool:
        """Проверяет схожесть цветовых схем"""
        if not colors1 or not colors2:
            return False

        # Simple similarity check - can be enhanced with proper color distance
        colors1_list = list(colors1.values())[:3]
        return len(set(colors1_list) & set(colors2)) >= 2

    def get_learning_stats(self, bank: str) -> Dict:
        """Получает статистику обучения для банка"""
        learned = self._load_learned_data(bank)
        if not learned:
            return {"error": "No learning data found"}

        return {
            "bank": bank,
            "producers_learned": len(learned.get("learned_producers", [])),
            "fonts_learned": len(learned.get("learned_fonts", [])),
            "color_schemes_learned": len(learned.get("learned_colors", [])),
            "last_updated": learned.get("last_updated"),
            "quality_ranges": learned.get("quality_ranges", {}),
        }
