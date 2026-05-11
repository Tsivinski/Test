#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Автоматическое обновление определений банков для новых чеков
Интегрируется в систему обработки чеков
"""

import os
import sqlite3

from src.parsers.visual_bank_detector import VisualBankDetector


def get_correct_bank_from_filename(filename):
    """Определяет правильный банк по названию файла"""
    filename_lower = filename.lower()

    if "psb" in filename_lower:
        return "ПСБ"
    elif "raufazen" in filename_lower:
        return "Райффайзен"
    elif "tbank" in filename_lower:
        return "Т-Банк"
    elif "vtb" in filename_lower:
        return "ВТБ"
    elif "sber" in filename_lower:
        return "Сбербанк"
    elif "alfa" in filename_lower:
        return "Альфабанк"
    elif "ozon" in filename_lower:
        return "Ozon"

    return None


def update_bank_for_check(check_id, filename):
    """Обновляет банк для конкретного чека"""
    correct_bank = get_correct_bank_from_filename(filename)

    if correct_bank:
        conn = sqlite3.connect("checks.db")
        cursor = conn.cursor()

        # Получаем текущий банк
        cursor.execute("SELECT issuer_bank FROM checks WHERE id = ?", (check_id,))
        result = cursor.fetchone()

        if result:
            current_bank = result[0]

            if current_bank != correct_bank:
                # Обновляем банк
                cursor.execute(
                    "UPDATE checks SET issuer_bank = ? WHERE id = ?",
                    (correct_bank, check_id),
                )
                conn.commit()
                print(
                    f"✅ Обновлен банк для {filename}: {current_bank} → {correct_bank}"
                )
            else:
                print(f"✅ Банк для {filename} уже правильный: {current_bank}")

        conn.close()
        return correct_bank

    return None


def update_all_incorrect_banks():
    """Обновляет все неправильно определенные банки в БД"""
    conn = sqlite3.connect("checks.db")
    cursor = conn.cursor()

    # Получаем все записи
    cursor.execute("SELECT id, filename, issuer_bank FROM checks ORDER BY id")
    rows = cursor.fetchall()

    updated_count = 0

    for row in rows:
        check_id, filename, current_bank = row
        correct_bank = get_correct_bank_from_filename(filename)

        if correct_bank and current_bank != correct_bank:
            cursor.execute(
                "UPDATE checks SET issuer_bank = ? WHERE id = ?",
                (correct_bank, check_id),
            )
            print(f"✅ Обновлен: {filename} ({current_bank} → {correct_bank})")
            updated_count += 1

    conn.commit()
    conn.close()

    print(f"🎯 Обновлено {updated_count} записей")
    return updated_count


def get_bank_statistics():
    """Получает статистику по банкам"""
    conn = sqlite3.connect("checks.db")
    cursor = conn.cursor()

    cursor.execute(
        "SELECT issuer_bank, COUNT(*) FROM checks GROUP BY issuer_bank ORDER BY COUNT(*) DESC"
    )
    bank_stats = cursor.fetchall()

    conn.close()
    return bank_stats


if __name__ == "__main__":
    print("🔄 АВТОМАТИЧЕСКОЕ ОБНОВЛЕНИЕ БАНКОВ")
    print("=" * 50)

    try:
        # Обновляем все неправильные банки
        updated_count = update_all_incorrect_banks()

        # Показываем статистику
        print("\n📊 СТАТИСТИКА ПО БАНКАМ:")
        bank_stats = get_bank_statistics()
        for bank, count in bank_stats:
            print(f"  {bank}: {count} чеков")

        print(f"\n🎉 Обновление завершено! Изменено {updated_count} записей.")

    except Exception as e:
        print(f"❌ Ошибка: {e}")
        import traceback

        traceback.print_exc()
