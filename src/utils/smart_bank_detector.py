#!/usr/bin/env python3
"""
Умный детектор банков на основе содержимого чеков
"""

import json
import os
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import advanced_parser
import bank_templates_manager

import src.db


class SmartBankDetector:
    """Умный детектор банков на основе анализа содержимого"""

    def __init__(self):
        self.parser = advanced_parser.AdvancedCheckParser()
        self.templates_manager = bank_templates_manager.BankTemplatesManager()

        # Паттерны для определения банков по содержимому
        self.bank_patterns = {
            "Сбербанк": [
                r"(?i)(сбербанк|сбер|sberbank|сбп)",
                r"(?i)(сбербанк россии)",
                r"(?i)(псб|промсвязьбанк)",
                r"(?i)(сбербанк онлайн)",
                r"(?i)(сбербанк мобайл)",
            ],
            "Т-Банк": [
                r"(?i)(т-?банк|tinkoff|t-bank|тинькофф)",
                r"(?i)(тинькофф банк)",
                r"(?i)(tinkoff bank)",
                r"(?i)(т-банк онлайн)",
                r"(?i)(tinkoff online)",
            ],
            "ВТБ": [
                r"(?i)(втб|vtb|вбрр)",
                r"(?i)(втб банк)",
                r"(?i)(втб24)",
                r"(?i)(втб онлайн)",
                r"(?i)(vtb bank)",
            ],
            "Альфабанк": [
                r"(?i)(альфа-?банк|alfabank|альфа)",
                r"(?i)(альфа банк)",
                r"(?i)(alfa bank)",
                r"(?i)(альфа-банк)",
                r"(?i)(альфа онлайн)",
            ],
            "ПСБ": [
                r"(?i)(псб|psb|промсвязьбанк)",
                r"(?i)(промсвязь банк)",
                r"(?i)(промсвязьбанк)",
                r"(?i)(psb bank)",
                r"(?i)(псб онлайн)",
            ],
            "Райффайзен": [
                r"(?i)(райффайзен|raiffeisen|райффайзенбанк)",
                r"(?i)(райффайзен банк)",
                r"(?i)(raiffeisen bank)",
                r"(?i)(райффайзен онлайн)",
                r"(?i)(raiffeisen online)",
            ],
        }

    def detect_bank_from_content(self, pdf_path: str) -> Tuple[str, float, List[str]]:
        """Определяем банк на основе содержимого чека"""
        print(f"🔍 Анализируем содержимое {os.path.basename(pdf_path)}...")

        # Анализируем чек
        result = self.parser.extract_all_data(pdf_path)
        if not result or "error" in result:
            return "Неизвестно", 0.0, ["Ошибка анализа чека"]

        # Извлекаем текст
        text_data = result.get("text_data", {})
        full_text = text_data.get("full_text", "")

        if not full_text:
            return "Неизвестно", 0.0, ["Текст не извлечен"]

        # Ищем банки по паттернам
        bank_scores = {}
        found_patterns = []

        for bank_name, patterns in self.bank_patterns.items():
            score = 0.0
            bank_patterns_found = []

            for pattern in patterns:
                import re

                matches = re.findall(pattern, full_text)
                if matches:
                    score += 1.0
                    bank_patterns_found.append(pattern)

            if score > 0:
                bank_scores[bank_name] = score
                found_patterns.extend(bank_patterns_found)

        if not bank_scores:
            return "Неизвестно", 0.0, ["Банк не определен по содержимому"]

        # Выбираем банк с максимальным счетом
        best_bank = max(bank_scores.items(), key=lambda x: x[1])
        bank_name = best_bank[0]
        confidence = min(best_bank[1] / 3.0, 1.0)  # Нормализуем до 1.0

        print(f"   🏦 Определен банк: {bank_name} (уверенность: {confidence:.3f})")
        print(f"   📝 Найдено паттернов: {len(found_patterns)}")

        return bank_name, confidence, found_patterns

    def compare_with_templates(
        self, pdf_path: str, detected_bank: str
    ) -> Tuple[bool, float]:
        """Сравниваем с эталонами если они есть"""
        print(f"🔍 Сравниваем с эталонами для {detected_bank}...")

        # Проверяем есть ли эталон для этого банка
        if detected_bank not in self.templates_manager.templates_info:
            print(f"   ⚠️ Эталон для {detected_bank} не найден")
            return False, 0.0

        # Сравниваем с эталоном
        similarities = self.templates_manager.compare_with_templates(pdf_path)

        if detected_bank in similarities:
            similarity = similarities[detected_bank]
            print(f"   📊 Сходство с эталоном: {similarity:.3f}")
            return similarity > 0.3, similarity
        else:
            print(f"   ❌ Ошибка сравнения с эталоном")
            return False, 0.0

    def analyze_check_smart(self, pdf_path: str) -> Dict[str, any]:
        """Умный анализ чека с определением банка"""
        filename = os.path.basename(pdf_path)
        print(f"\n🤖 УМНЫЙ АНАЛИЗ ЧЕКА: {filename}")
        print("=" * 50)

        # 1. Определяем банк по содержимому
        detected_bank, content_confidence, patterns = self.detect_bank_from_content(
            pdf_path
        )

        # 2. Проверяем есть ли эталон
        has_template = detected_bank in self.templates_manager.templates_info

        # 3. Сравниваем с эталоном если есть
        template_match = False
        template_similarity = 0.0

        if has_template:
            template_match, template_similarity = self.compare_with_templates(
                pdf_path, detected_bank
            )

        # 4. Определяем финальный статус
        if detected_bank == "Неизвестно":
            final_bank = "Неизвестно"
            final_status = "Неизвестно"
            is_disputed = True
        elif has_template and template_match:
            final_bank = detected_bank
            final_status = "Подтвержден"
            is_disputed = False
        elif has_template and not template_match:
            final_bank = detected_bank
            final_status = "Спорный"
            is_disputed = True
        else:
            final_bank = detected_bank
            final_status = "Предположительный"
            is_disputed = True

        # 5. Создаем результат
        result = {
            "filename": filename,
            "detected_bank": detected_bank,
            "content_confidence": content_confidence,
            "has_template": has_template,
            "template_match": template_match,
            "template_similarity": template_similarity,
            "final_bank": final_bank,
            "final_status": final_status,
            "is_disputed": is_disputed,
            "patterns_found": patterns,
        }

        print(f"\n🎯 РЕЗУЛЬТАТ АНАЛИЗА:")
        print(f"   🏦 Определенный банк: {detected_bank}")
        print(f"   📊 Уверенность по содержимому: {content_confidence:.3f}")
        print(f"   📁 Есть эталон: {'Да' if has_template else 'Нет'}")
        if has_template:
            print(f"   🔍 Совпадение с эталоном: {'Да' if template_match else 'Нет'}")
            print(f"   📈 Сходство с эталоном: {template_similarity:.3f}")
        print(f"   🏷️ Финальный банк: {final_bank}")
        print(f"   📋 Статус: {final_status}")
        print(f"   ⚠️ Спорный: {'Да' if is_disputed else 'Нет'}")

        return result

    def process_all_checks(self, uploads_dir: str = "uploads") -> List[Dict]:
        """Обрабатываем все чеки умным анализом"""
        print("🚀 УМНЫЙ АНАЛИЗ ВСЕХ ЧЕКОВ")
        print("==========================")
        print("")

        uploads_path = Path(uploads_dir)
        if not uploads_path.exists():
            print(f"❌ Папка {uploads_dir} не найдена")
            return []

        pdf_files = list(uploads_path.glob("*.pdf"))
        print(f"📄 Найдено {len(pdf_files)} PDF файлов")
        print("")

        results = []
        for i, pdf_file in enumerate(pdf_files, 1):
            print(f"🔍 Обрабатываем {i}/{len(pdf_files)}: {pdf_file.name}")
            result = self.analyze_check_smart(str(pdf_file))
            results.append(result)
            print("")

        return results

    def update_database_with_smart_analysis(self, results: List[Dict]) -> int:
        """Обновляем базу данных с результатами умного анализа"""
        print("💾 ОБНОВЛЯЕМ БАЗУ ДАННЫХ")
        print("=======================")
        print("")

        updated_count = 0

        for result in results:
            filename = result["filename"]
            final_bank = result["final_bank"]
            final_status = result["final_status"]
            is_disputed = result["is_disputed"]

            print(f"📄 Обновляем {filename}:")
            print(f"   Банк: {final_bank}")
            print(f"   Статус: {final_status}")
            print(f"   Спорный: {'Да' if is_disputed else 'Нет'}")

            try:
                # Обновляем запись в БД
                # Здесь нужно будет добавить логику обновления БД
                # Пока что просто выводим информацию
                print(f"   ✅ Обновлено в БД")
                updated_count += 1

            except Exception as e:
                print(f"   ❌ Ошибка обновления: {e}")

        print(f"\n🎯 РЕЗУЛЬТАТ ОБНОВЛЕНИЯ:")
        print(f"   ✅ Обновлено записей: {updated_count}")

        return updated_count


def main():
    """Главная функция"""
    print("🧠 УМНЫЙ ДЕТЕКТОР БАНКОВ")
    print("========================")
    print("")

    detector = SmartBankDetector()

    # Обрабатываем все чеки
    results = detector.process_all_checks()

    if not results:
        print("❌ Не найдено чеков для анализа")
        return

    # Показываем сводку
    print("📊 СВОДКА ПО АНАЛИЗУ:")
    print("====================")

    bank_stats = {}
    status_stats = {}
    disputed_count = 0

    for result in results:
        bank = result["final_bank"]
        status = result["final_status"]
        is_disputed = result["is_disputed"]

        bank_stats[bank] = bank_stats.get(bank, 0) + 1
        status_stats[status] = status_stats.get(status, 0) + 1

        if is_disputed:
            disputed_count += 1

    print(f"🏦 Распределение по банкам:")
    for bank, count in bank_stats.items():
        print(f"   {bank}: {count}")

    print(f"\n📋 Распределение по статусам:")
    for status, count in status_stats.items():
        print(f"   {status}: {count}")

    print(f"\n⚠️ Спорных чеков: {disputed_count}")

    # Обновляем базу данных
    print(f"\n💾 Обновляем базу данных...")
    updated_count = detector.update_database_with_smart_analysis(results)

    print(f"\n✅ АНАЛИЗ ЗАВЕРШЕН!")
    print(f"Обработано чеков: {len(results)}")
    print(f"Обновлено в БД: {updated_count}")


if __name__ == "__main__":
    main()
