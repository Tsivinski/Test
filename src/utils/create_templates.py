#!/usr/bin/env python3
"""
Скрипт для создания эталонных образцов из лучших чеков
"""

import os
import shutil
from pathlib import Path

import advanced_parser
import bank_templates_manager


def create_templates_from_best_checks():
    """Создаем эталоны из лучших чеков"""
    print("🏦 СОЗДАНИЕ ЭТАЛОННЫХ ОБРАЗЦОВ")
    print("=============================")
    print("")

    # Маппинг файлов на банки
    bank_mapping = {
        "sber_01.pdf": "Сбербанк",
        "sber_02.pdf": "Сбербанк",
        "sber_03.pdf": "Сбербанк",
        "sber_04.pdf": "Сбербанк",
        "sber_05.pdf": "Сбербанк",
        "tbank_01.pdf": "Т-Банк",
        "tbank_02.pdf": "Т-Банк",
        "tbank_03.pdf": "Т-Банк",
        "tbank_04.pdf": "Т-Банк",
        "tbank_05.pdf": "Т-Банк",
        "vtb_01.pdf": "ВТБ",
        "alfa_01.pdf": "Альфабанк",
        "psb_01.pdf": "ПСБ",
        "raufazen_01.pdf": "Райффайзен",
        "raufazen_02.pdf": "Райффайзен",
    }

    # Анализируем чеки и выбираем лучшие
    parser = advanced_parser.AdvancedCheckParser()
    best_checks = {}

    print("🔍 Анализируем чеки для выбора эталонов...")

    for filename, bank_name in bank_mapping.items():
        file_path = f"uploads/{filename}"
        if not os.path.exists(file_path):
            continue

        print(f"   📄 Анализируем {filename}...")
        result = parser.extract_all_data(file_path)

        if result and "error" not in result:
            # Вычисляем качество чека
            quality_score = calculate_quality_score(result)
            print(f"      Качество: {quality_score:.2f}")

            if (
                bank_name not in best_checks
                or quality_score > best_checks[bank_name]["quality"]
            ):
                best_checks[bank_name] = {
                    "file": filename,
                    "quality": quality_score,
                    "result": result,
                }

    print(f"\n🏆 Найдено {len(best_checks)} лучших чеков для эталонов:")
    for bank, data in best_checks.items():
        print(f"   {bank}: {data['file']} (качество: {data['quality']:.2f})")

    # Создаем эталоны
    print(f"\n📁 Создаем эталоны...")
    created_count = 0

    for bank_name, data in best_checks.items():
        source_file = f"uploads/{data['file']}"
        template_file = f"templates/banks/{bank_name}/{bank_name}_template.pdf"

        try:
            # Копируем файл
            shutil.copy2(source_file, template_file)
            print(f"   ✅ Создан эталон: {template_file}")
            created_count += 1

        except Exception as e:
            print(f"   ❌ Ошибка создания эталона для {bank_name}: {e}")

    print(f"\n🎯 РЕЗУЛЬТАТ:")
    print(f"   ✅ Создано эталонов: {created_count}")
    print(f"   📁 Расположение: templates/banks/")
    print(f"   🔄 Система автоматически использует новые эталоны")

    return created_count


def calculate_quality_score(result):
    """Вычисляем качество чека для эталона"""
    score = 0.0

    # Проверяем основные поля
    if result.get("bank") and result["bank"] != "Неизвестно":
        score += 0.3
    if result.get("amount"):
        score += 0.2
    if result.get("date"):
        score += 0.1
    if result.get("time"):
        score += 0.1
    if result.get("status"):
        score += 0.1

    # Проверяем метаданные
    metadata = result.get("metadata", {})
    if metadata.get("producer"):
        score += 0.1
    if metadata.get("created"):
        score += 0.05
    if metadata.get("modified"):
        score += 0.05

    return min(score, 1.0)


def show_template_structure():
    """Показываем структуру эталонов"""
    print("\n📂 СТРУКТУРА ЭТАЛОНОВ:")
    print("=====================")

    templates_dir = Path("templates/banks")
    if templates_dir.exists():
        for bank_dir in templates_dir.iterdir():
            if bank_dir.is_dir():
                print(f"\n🏦 {bank_dir.name}/")
                for file in bank_dir.iterdir():
                    if file.is_file():
                        size = file.stat().st_size
                        print(f"   📄 {file.name} ({size} байт)")
    else:
        print("   ❌ Папка templates/banks не найдена")


def main():
    """Главная функция"""
    print("🚀 СОЗДАНИЕ ЭТАЛОННЫХ ОБРАЗЦОВ ИЗ ЛУЧШИХ ЧЕКОВ")
    print("==============================================")
    print("")

    # Создаем эталоны
    created_count = create_templates_from_best_checks()

    # Показываем структуру
    show_template_structure()

    print(f"\n✅ ГОТОВО!")
    print(f"Создано {created_count} эталонных образцов")
    print(f"Система автоматически будет использовать их для обучения ИИ")


if __name__ == "__main__":
    main()
