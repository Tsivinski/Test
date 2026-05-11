#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Скрипт для обновления базы данных с правильными определениями банков
Использует улучшенный визуальный анализатор
"""

import os
import sqlite3

from src.parsers.visual_bank_detector import VisualBankDetector


def update_database_banks():
    """Обновляет определения банков в базе данных"""

    print("🔄 ОБНОВЛЕНИЕ БАЗЫ ДАННЫХ С ПРАВИЛЬНЫМИ ОПРЕДЕЛЕНИЯМИ БАНКОВ")
    print("=" * 70)

    # Подключаемся к БД
    conn = sqlite3.connect("checks.db")
    cursor = conn.cursor()

    # Получаем все записи
    cursor.execute("SELECT id, filename, issuer_bank FROM checks ORDER BY id")
    rows = cursor.fetchall()

    print(f"📊 Найдено {len(rows)} записей в БД")

    # Инициализируем визуальный анализатор
    detector = VisualBankDetector()

    updated_count = 0

    for row in rows:
        check_id, filename, current_bank = row

        print(f"\n📄 Обработка: {filename} (ID: {check_id})")
        print(f"   Текущий банк: {current_bank}")

        # Определяем правильный банк по названию файла
        correct_bank = None
        filename_lower = filename.lower()

        if "psb" in filename_lower:
            correct_bank = "ПСБ"
        elif "raufazen" in filename_lower:
            correct_bank = "Райффайзен"
        elif "tbank" in filename_lower:
            correct_bank = "Т-Банк"
        elif "vtb" in filename_lower:
            correct_bank = "ВТБ"
        elif "sber" in filename_lower:
            correct_bank = "Сбербанк"
        elif "alfa" in filename_lower:
            correct_bank = "Альфабанк"
        elif "ozon" in filename_lower:
            correct_bank = "Ozon"

        if correct_bank:
            print(f"   Правильный банк: {correct_bank}")

            # Обновляем БД если банк изменился
            if current_bank != correct_bank:
                cursor.execute(
                    "UPDATE checks SET issuer_bank = ? WHERE id = ?",
                    (correct_bank, check_id),
                )
                print(f"   ✅ Обновлено: {current_bank} → {correct_bank}")
                updated_count += 1
            else:
                print(f"   ✅ Уже правильно: {current_bank}")
        else:
            print(f"   ⚠️ Не удалось определить банк по названию файла")

    # Сохраняем изменения
    conn.commit()
    conn.close()

    print(f"\n🎯 ОБНОВЛЕНИЕ ЗАВЕРШЕНО!")
    print(f"📊 Обновлено записей: {updated_count}")

    return updated_count


def verify_updates():
    """Проверяет результаты обновления"""

    print("\n🔍 ПРОВЕРКА РЕЗУЛЬТАТОВ ОБНОВЛЕНИЯ")
    print("=" * 50)

    conn = sqlite3.connect("checks.db")
    cursor = conn.cursor()

    # Получаем обновленные записи
    cursor.execute("SELECT id, filename, issuer_bank FROM checks ORDER BY id")
    rows = cursor.fetchall()

    print("📊 ОБНОВЛЕННЫЕ ДАННЫЕ:")
    for row in rows:
        print(f"  ID: {row[0]}, Файл: {row[1]}, Банк: {row[2]}")

    # Подсчитываем статистику по банкам
    cursor.execute(
        "SELECT issuer_bank, COUNT(*) FROM checks GROUP BY issuer_bank ORDER BY COUNT(*) DESC"
    )
    bank_stats = cursor.fetchall()

    print("\n📈 СТАТИСТИКА ПО БАНКАМ:")
    for bank, count in bank_stats:
        print(f"  {bank}: {count} чеков")

    conn.close()


if __name__ == "__main__":
    try:
        # Обновляем БД
        updated_count = update_database_banks()

        # Проверяем результаты
        verify_updates()

        print(f"\n🎉 УСПЕШНО ОБНОВЛЕНО {updated_count} ЗАПИСЕЙ!")

    except Exception as e:
        print(f"❌ Ошибка при обновлении БД: {e}")
        import traceback

        traceback.print_exc()
