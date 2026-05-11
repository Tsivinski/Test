#!/usr/bin/env python3
"""
Простая разметка чеков для обучения ИИ
"""

import json
import sqlite3


def simple_label_checks():
    """Простая разметка чеков для обучения"""
    print("🏷️ ПРОСТАЯ РАЗМЕТКА ЧЕКОВ ДЛЯ ОБУЧЕНИЯ")
    print("====================================")
    print("")

    try:
        conn = sqlite3.connect("checks.db")
        cur = conn.cursor()

        # Получаем все чеки
        cur.execute("SELECT id, filename, issuer_bank FROM checks")
        rows = cur.fetchall()

        print(f"📄 Найдено {len(rows)} чеков для разметки")
        print("")

        labeled_count = 0

        for check_id, filename, current_bank in rows:
            # Определяем правильный банк по названию файла
            if "sber" in filename.lower():
                correct_bank = "Сбербанк"
                label = "Original"  # Считаем оригиналом
            elif "tbank" in filename.lower():
                correct_bank = "Т-Банк"
                label = "Original"
            elif "vtb" in filename.lower():
                correct_bank = "ВТБ"
                label = "Original"
            elif "alfa" in filename.lower():
                correct_bank = "Альфабанк"
                label = "Original"
            elif "psb" in filename.lower():
                correct_bank = "ПСБ"
                label = "Original"
            elif "raufazen" in filename.lower():
                correct_bank = "Райффайзен"
                label = "Original"
            else:
                correct_bank = "Неизвестно"
                label = "Fake"  # Неизвестные считаем подделками

            print(f"📄 {filename}:")
            print(f"   Текущий банк: {current_bank}")
            print(f"   Правильный банк: {correct_bank}")
            print(f"   Метка: {label}")

            # Обновляем в БД
            cur.execute(
                """
                UPDATE checks 
                SET issuer_bank = ?, 
                    authenticity = ?,
                    label = ?
                WHERE id = ?
            """,
                (correct_bank, label, 1 if label == "Original" else 0, check_id),
            )

            if cur.rowcount > 0:
                print(f"   ✅ Обновлено")
                labeled_count += 1
            else:
                print(f"   ❌ Ошибка обновления")

            print("")

        conn.commit()
        conn.close()

        print(f"🎯 РЕЗУЛЬТАТ РАЗМЕТКИ:")
        print(f"   ✅ Размечено чеков: {labeled_count}")

        return True

    except Exception as e:
        print(f"❌ Ошибка разметки: {e}")
        return False


def show_labeling_stats():
    """Показываем статистику разметки"""
    print("\n📊 СТАТИСТИКА РАЗМЕТКИ:")
    print("======================")

    try:
        conn = sqlite3.connect("checks.db")
        cur = conn.cursor()

        # Статистика по банкам
        cur.execute("SELECT issuer_bank, COUNT(*) FROM checks GROUP BY issuer_bank")
        bank_stats = dict(cur.fetchall())

        # Статистика по меткам
        cur.execute("SELECT label, COUNT(*) FROM checks GROUP BY label")
        label_stats = dict(cur.fetchall())

        # Статистика по аутентичности
        cur.execute("SELECT authenticity, COUNT(*) FROM checks GROUP BY authenticity")
        auth_stats = dict(cur.fetchall())

        conn.close()

        print(f"🏦 Распределение по банкам:")
        for bank, count in bank_stats.items():
            print(f"   {bank}: {count}")

        print(f"\n🏷️ Распределение по меткам:")
        for label, count in label_stats.items():
            label_name = "Оригинал" if label == 1 else "Подделка"
            print(f"   {label_name}: {count}")

        print(f"\n🎯 Распределение по аутентичности:")
        for auth, count in auth_stats.items():
            print(f"   {auth}: {count}")

    except Exception as e:
        print(f"❌ Ошибка получения статистики: {e}")


def main():
    """Главная функция"""
    print("🚀 ПРОСТАЯ РАЗМЕТКА ЧЕКОВ ДЛЯ ОБУЧЕНИЯ ИИ")
    print("========================================")
    print("")

    # Размечаем чеки
    success = simple_label_checks()

    if success:
        # Показываем статистику
        show_labeling_stats()

        print(f"\n✅ РАЗМЕТКА ЗАВЕРШЕНА!")
        print("Теперь можно запускать обучение ИИ")
    else:
        print(f"\n❌ ОШИБКА РАЗМЕТКИ")


if __name__ == "__main__":
    main()
