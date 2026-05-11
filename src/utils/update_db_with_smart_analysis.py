#!/usr/bin/env python3
"""
Обновление базы данных с результатами умного анализа
"""

import json
import os
import sqlite3
from pathlib import Path

import smart_bank_detector


def update_database_with_smart_results():
    """Обновляем БД с результатами умного анализа"""
    print("💾 ОБНОВЛЕНИЕ БД С УМНЫМ АНАЛИЗОМ")
    print("=================================")
    print("")

    # Запускаем умный анализ
    detector = smart_bank_detector.SmartBankDetector()
    results = detector.process_all_checks()

    if not results:
        print("❌ Нет результатов для обновления")
        return False

    # Подключаемся к БД
    try:
        conn = sqlite3.connect("checks.db")
        cur = conn.cursor()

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

            # Обновляем запись в БД
            cur.execute(
                """
                UPDATE checks 
                SET issuer_bank = ?, 
                    authenticity = ?,
                    verdicts = ?
                WHERE filename = ?
            """,
                (
                    final_bank,
                    "Suspicious" if is_disputed else "Original",
                    final_status,
                    filename,
                ),
            )

            if cur.rowcount > 0:
                print(f"   ✅ Обновлено в БД")
                updated_count += 1
            else:
                print(f"   ⚠️ Запись не найдена")

        conn.commit()
        conn.close()

        print(f"\n🎯 РЕЗУЛЬТАТ ОБНОВЛЕНИЯ:")
        print(f"   ✅ Обновлено записей: {updated_count}")

        return True

    except Exception as e:
        print(f"❌ Ошибка обновления БД: {e}")
        return False


def show_updated_stats():
    """Показываем обновленную статистику"""
    print("\n📊 ОБНОВЛЕННАЯ СТАТИСТИКА:")
    print("=========================")

    try:
        conn = sqlite3.connect("checks.db")
        cur = conn.cursor()

        # Статистика по банкам
        cur.execute("SELECT issuer_bank, COUNT(*) FROM checks GROUP BY issuer_bank")
        bank_stats = dict(cur.fetchall())

        # Статистика по вердиктам
        cur.execute("SELECT authenticity, COUNT(*) FROM checks GROUP BY authenticity")
        verdict_stats = dict(cur.fetchall())

        # Общее количество
        cur.execute("SELECT COUNT(*) FROM checks")
        total_count = cur.fetchone()[0]

        conn.close()

        print(f"📄 Всего чеков: {total_count}")
        print(f"\n🏦 Распределение по банкам:")
        for bank, count in bank_stats.items():
            print(f"   {bank}: {count}")

        print(f"\n🎯 Распределение по вердиктам:")
        for verdict, count in verdict_stats.items():
            print(f"   {verdict}: {count}")

    except Exception as e:
        print(f"❌ Ошибка получения статистики: {e}")


def main():
    """Главная функция"""
    print("🚀 ОБНОВЛЕНИЕ БД С УМНЫМ АНАЛИЗОМ")
    print("=================================")
    print("")

    # Обновляем БД
    success = update_database_with_smart_results()

    if success:
        # Показываем статистику
        show_updated_stats()

        print(f"\n✅ БД УСПЕШНО ОБНОВЛЕНА!")
        print("Теперь можно запускать обучение ИИ")
    else:
        print(f"\n❌ ОШИБКА ОБНОВЛЕНИЯ БД")


if __name__ == "__main__":
    main()
