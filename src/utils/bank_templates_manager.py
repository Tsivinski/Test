#!/usr/bin/env python3
"""
Менеджер эталонных образцов банков
"""

import json
import os
import shutil
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Tuple
import base64

from src.parsers.advanced_parser import AdvancedCheckParser
import cv2
import numpy as np
from sklearn.metrics.pairwise import cosine_similarity


class BankTemplatesManager:
    """Менеджер эталонных образцов банков"""

    def _clean_data_for_json(self, data):
        """Очищает данные от bytes объектов для JSON сериализации"""
        if isinstance(data, dict):
            return {k: self._clean_data_for_json(v) for k, v in data.items()}
        elif isinstance(data, list):
            return [self._clean_data_for_json(item) for item in data]
        elif isinstance(data, bytes):
            # Конвертируем bytes в base64 строку
            return base64.b64encode(data).decode('utf-8')
        elif isinstance(data, np.ndarray):
            # Конвертируем numpy массивы в списки
            return data.tolist()
        else:
            return data

    def __init__(self):
        self.templates_dir = Path("templates/banks")
        self.templates_dir.mkdir(exist_ok=True)
        self.templates_info_file = self.templates_dir / "templates_info.json"
        self.templates_info = self._load_templates_info()

    def _load_templates_info(self) -> Dict:
        """Загружаем информацию о эталонах"""
        if self.templates_info_file.exists():
            with open(self.templates_info_file, "r", encoding="utf-8") as f:
                return json.load(f)
        return {}

    def _save_templates_info(self):
        """Сохраняем информацию о эталонах"""
        with open(self.templates_info_file, "w", encoding="utf-8") as f:
            json.dump(self.templates_info, f, ensure_ascii=False, indent=2)

    def create_template_from_check(self, check_path: str, bank_name: str) -> bool:
        """Создаем эталон из чека"""
        try:
            print(f"🏦 Создаем эталон для {bank_name} из {check_path}")

            # Анализируем чек
            parser = AdvancedCheckParser()
            result = parser.extract_all_data(check_path)

            if not result:
                print(f"   ❌ Не удалось проанализировать чек")
                return False

            # Создаем папку для банка
            bank_dir = self.templates_dir / bank_name
            bank_dir.mkdir(exist_ok=True)

            # Копируем файл
            template_file = bank_dir / f"{bank_name}_template.pdf"
            shutil.copy2(check_path, template_file)

            # Сохраняем метаданные эталона (очищаем от bytes объектов)
            template_info = {
                "bank_name": bank_name,
                "template_file": str(template_file),
                "source_file": check_path,
                "analysis_result": self._clean_data_for_json(result),
                "created_at": datetime.now().isoformat(),
                "features": self._clean_data_for_json(result.get("features", {})),
                "metadata": self._clean_data_for_json(result.get("metadata", {})),
                "confidence_score": 1.0,  # Идеальный образец
            }

            self.templates_info[bank_name] = template_info
            self._save_templates_info()

            print(f"   ✅ Эталон создан: {template_file}")
            return True

        except Exception as e:
            print(f"   ❌ Ошибка создания эталона: {e}")
            return False

    def find_best_template_candidates(self, checks_data: List[Dict]) -> Dict[str, Dict]:
        """Находим лучшие кандидаты для эталонов"""
        print("🔍 Ищем лучших кандидатов для эталонов...")

        bank_candidates = {}

        for check in checks_data:
            bank = check.get("analysis_result", {}).get("bank", "Неизвестно")
            if bank == "Неизвестно":
                continue

            if bank not in bank_candidates:
                bank_candidates[bank] = []

            # Оцениваем качество чека
            quality_score = self._calculate_quality_score(check)
            bank_candidates[bank].append(
                {
                    "file": check["filename"],
                    "quality_score": quality_score,
                    "analysis": check["analysis_result"],
                }
            )

        # Выбираем лучших кандидатов
        best_candidates = {}
        for bank, candidates in bank_candidates.items():
            if candidates:
                # Сортируем по качеству
                candidates.sort(key=lambda x: x["quality_score"], reverse=True)
                best_candidates[bank] = candidates[0]
                print(
                    f"   🏆 Лучший кандидат для {bank}: {candidates[0]['file']} (качество: {candidates[0]['quality_score']:.2f})"
                )

        return best_candidates

    def _calculate_quality_score(self, check: Dict) -> float:
        """Вычисляем качество чека для эталона"""
        analysis = check.get("analysis_result", {})

        score = 0.0

        # Полнота данных
        if analysis.get("bank") and analysis["bank"] != "Неизвестно":
            score += 0.3
        if analysis.get("date"):
            score += 0.2
        if analysis.get("time"):
            score += 0.1
        if analysis.get("amount"):
            score += 0.2
        if analysis.get("status"):
            score += 0.1
        if analysis.get("producer"):
            score += 0.1

        # Качество метаданных
        metadata = analysis.get("metadata", {})
        if metadata.get("created"):
            score += 0.05
        if metadata.get("modified"):
            score += 0.05

        return min(score, 1.0)

    def auto_create_templates(self, checks_data: List[Dict]) -> int:
        """Автоматически создаем эталоны"""
        print("🤖 Автоматическое создание эталонов...")

        # Находим лучших кандидатов
        candidates = self.find_best_template_candidates(checks_data)

        created_count = 0
        for bank, candidate in candidates.items():
            if bank not in self.templates_info:
                from src.utils.paths import get_uploads_path
                source_file = get_uploads_path(candidate['file'])
                if source_file.exists():
                    if self.create_template_from_check(source_file, bank):
                        created_count += 1

        print(f"✅ Создано {created_count} новых эталонов")
        return created_count

    def compare_with_templates(self, check_path: str) -> Dict[str, float]:
        """Сравниваем чек с эталонами"""
        print(f"🔍 Сравниваем {check_path} с эталонами...")

        similarities = {}

        # Анализируем текущий чек
        parser = AdvancedCheckParser()
        current_result = parser.extract_all_data(check_path)

        if not current_result:
            return similarities

        current_features = current_result.get("features", {})

        # Сравниваем с каждым эталоном
        for bank_name, template_info in self.templates_info.items():
            template_features = template_info.get("features", {})

            # Вычисляем сходство
            similarity = self._calculate_similarity(current_features, template_features)
            similarities[bank_name] = similarity

            print(f"   🏦 {bank_name}: {similarity:.3f}")

        return similarities

    def _calculate_similarity(self, features1: Dict, features2: Dict) -> float:
        """Вычисляем сходство между признаками"""
        # Создаем векторы признаков
        all_keys = set(features1.keys()) | set(features2.keys())

        vector1 = []
        vector2 = []

        for key in all_keys:
            val1 = features1.get(key, 0)
            val2 = features2.get(key, 0)

            # Нормализуем значения
            if isinstance(val1, (int, float)) and isinstance(val2, (int, float)):
                vector1.append(float(val1))
                vector2.append(float(val2))
            else:
                # Для нечисловых значений используем 0
                vector1.append(0.0)
                vector2.append(0.0)

        if not vector1 or not vector2:
            return 0.0

        # Вычисляем косинусное сходство
        try:
            similarity = cosine_similarity([vector1], [vector2])[0][0]
            return float(similarity)
        except:
            return 0.0

    def get_bank_prediction(self, check_path: str) -> Tuple[str, float]:
        """Предсказываем банк на основе эталонов"""
        similarities = self.compare_with_templates(check_path)

        if not similarities:
            return "Неизвестно", 0.0

        # Находим наиболее похожий банк
        best_bank = max(similarities.items(), key=lambda x: x[1])

        # Если сходство слишком низкое, считаем неизвестным
        if best_bank[1] < 0.3:
            return "Неизвестно", best_bank[1]

        return best_bank[0], best_bank[1]
    
    def get_template_score(self, check_path: str) -> float:
        """
        Получить единый template_score (0.0-1.0) для чека
        
        Args:
            check_path: Путь к PDF файлу чека
        
        Returns:
            template_score: 0.0-1.0, где 1.0 = идеальное совпадение с эталоном
        """
        similarities = self.compare_with_templates(check_path)
        
        if not similarities:
            # Если нет эталонов, возвращаем нейтральное значение
            return 0.5
        
        # Возвращаем максимальное сходство с любым эталоном
        max_similarity = max(similarities.values())
        return float(max_similarity)

    def detect_anomalies(self, check_path: str) -> List[str]:
        """Обнаруживаем аномалии в чеке"""
        print(f"🔍 Анализируем аномалии в {check_path}...")

        anomalies = []

        # Анализируем чек
        parser = AdvancedCheckParser()
        result = parser.extract_all_data(check_path)

        if not result:
            anomalies.append("Не удалось проанализировать чек")
            return anomalies

        # Проверяем базовые аномалии
        if not result.get("bank") or result["bank"] == "Неизвестно":
            anomalies.append("Банк не определен")

        if not result.get("date"):
            anomalies.append("Дата не найдена")

        if not result.get("time"):
            anomalies.append("Время не найдено")

        if not result.get("amount"):
            anomalies.append("Сумма не найдена")

        # Проверяем метаданные
        metadata = result.get("metadata", {})
        if metadata.get("producer"):
            producer = metadata["producer"].lower()
            bank = result.get("bank", "").lower()

            # Проверяем соответствие producer и банка
            if "sber" in producer and "сбер" not in bank:
                anomalies.append(
                    "Producer указывает на Сбербанк, но банк не определен как Сбербанк"
                )
            elif "tinkoff" in producer and "т-банк" not in bank:
                anomalies.append(
                    "Producer указывает на Т-Банк, но банк не определен как Т-Банк"
                )

        # Проверяем даты
        if metadata.get("created") and metadata.get("modified"):
            try:
                from datetime import datetime

                created = datetime.fromisoformat(
                    metadata["created"].replace("Z", "+00:00")
                )
                modified = datetime.fromisoformat(
                    metadata["modified"].replace("Z", "+00:00")
                )

                if modified < created:
                    anomalies.append("Дата модификации раньше даты создания")

                # Проверяем разумность дат
                now = datetime.now()
                if created > now:
                    anomalies.append("Дата создания в будущем")
                if modified > now:
                    anomalies.append("Дата модификации в будущем")

            except:
                anomalies.append("Некорректные даты в метаданных")

        print(f"   🔍 Найдено аномалий: {len(anomalies)}")
        for anomaly in anomalies:
            print(f"      ⚠️ {anomaly}")

        return anomalies


def main():
    """Тестируем менеджер эталонов"""
    print("🧪 ТЕСТИРУЕМ МЕНЕДЖЕР ЭТАЛОНОВ")
    print("==============================")

    manager = BankTemplatesManager()

    # Создаем эталоны для известных банков
    known_banks = {
        "Сбербанк": "sber_01.pdf",
        "ВТБ": "vtb_01.pdf",
        "Т-Банк": "tbank_01.pdf",
        "Альфабанк": "alfa_01.pdf",
        "ПСБ": "psb_01.pdf",
        "Райффайзен": "raufazen_01.pdf",
    }

    print("\n🏦 Создаем эталоны для известных банков:")
    from src.utils.paths import get_uploads_path
    for bank, file in known_banks.items():
        file_path = get_uploads_path(file)
        if file_path.exists():
            manager.create_template_from_check(str(file_path), bank)
        else:
            print(f"   ❌ Файл {file_path} не найден")

    print("\n✅ Менеджер эталонов готов к работе!")


if __name__ == "__main__":
    main()
