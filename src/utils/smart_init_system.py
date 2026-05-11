#!/usr/bin/env python3
"""
Умная инициализация системы без очистки БД
"""

import os
import sqlite3
from pathlib import Path

import advanced_parser

import src.db


def check_database_status():
    """Проверяем статус базы данных"""
    print("🔍 ПРОВЕРКА СТАТУСА БД")
    print("=====================")
    print("")

    if not os.path.exists("checks.db"):
        print("❌ База данных не найдена")
        return False

    try:
        conn = sqlite3.connect("checks.db")
        cur = conn.cursor()

        # Проверяем количество записей
        cur.execute("SELECT COUNT(*) FROM checks")
        count = cur.fetchone()[0]

        # Проверяем банки
        cur.execute("SELECT issuer_bank, COUNT(*) FROM checks GROUP BY issuer_bank")
        bank_stats = dict(cur.fetchall())

        # Проверяем метки
        cur.execute("SELECT label, COUNT(*) FROM checks GROUP BY label")
        label_stats = dict(cur.fetchall())

        conn.close()

        print(f"📄 Всего записей: {count}")
        print(f"🏦 Банки: {bank_stats}")
        print(f"🏷️ Метки: {label_stats}")

        # Проверяем есть ли правильные данные
        has_known_banks = any(bank != "Неизвестно" for bank in bank_stats.keys())
        has_labels = any(label is not None for label in label_stats.keys())

        if has_known_banks and has_labels:
            print("✅ БД содержит правильные данные")
            return True
        else:
            print("⚠️ БД содержит неполные данные")
            return False

    except Exception as e:
        print(f"❌ Ошибка проверки БД: {e}")
        return False


def fix_database_data():
    """Исправляем данные в БД без пересоздания"""
    print("\n🔧 ИСПРАВЛЕНИЕ ДАННЫХ В БД")
    print("=========================")
    print("")

    try:
        conn = sqlite3.connect("checks.db")
        cur = conn.cursor()

        # Маппинг файлов на правильные банки и метки
        bank_mapping = {
            "sber_01.pdf": ("Сбербанк", 1, "Original"),
            "sber_02.pdf": ("Сбербанк", 1, "Original"),
            "sber_03.pdf": ("Сбербанк", 1, "Original"),
            "sber_04.pdf": ("Сбербанк", 1, "Original"),
            "sber_05.pdf": ("Сбербанк", 1, "Original"),
            "tbank_01.pdf": ("Т-Банк", 1, "Original"),
            "tbank_02.pdf": ("Т-Банк", 1, "Original"),
            "tbank_03.pdf": ("Т-Банк", 1, "Original"),
            "tbank_04.pdf": ("Т-Банк", 1, "Original"),
            "tbank_05.pdf": ("Т-Банк", 1, "Original"),
            "vtb_01.pdf": ("ВТБ", 1, "Original"),
            "alfa_01.pdf": ("Альфабанк", 1, "Original"),
            "psb_01.pdf": ("ПСБ", 1, "Original"),
            "raufazen_01.pdf": ("Райффайзен", 1, "Original"),
            "raufazen_02.pdf": ("Райффайзен", 1, "Original"),
            "ozon_01.pdf": ("Ozon", 0, "Fake"),
            "ozon_02.pdf": ("Ozon", 0, "Fake"),
        }

        updated_count = 0

        for filename, (bank, label, auth) in bank_mapping.items():
            # Обновляем запись
            cur.execute(
                """
                UPDATE checks 
                SET issuer_bank = ?, label = ?, authenticity = ?
                WHERE filename = ?
            """,
                (bank, label, auth, filename),
            )

            if cur.rowcount > 0:
                updated_count += 1
                print(f"   ✅ {filename}: {bank} -> {auth}")

        conn.commit()

        # Проверяем результат
        cur.execute("SELECT issuer_bank, COUNT(*) FROM checks GROUP BY issuer_bank")
        bank_stats = dict(cur.fetchall())

        cur.execute("SELECT label, COUNT(*) FROM checks GROUP BY label")
        label_stats = dict(cur.fetchall())

        conn.close()

        print(f"\n📊 РЕЗУЛЬТАТ ИСПРАВЛЕНИЯ:")
        print(f"   ✅ Обновлено записей: {updated_count}")
        print(f"   🏦 Банки: {bank_stats}")
        print(f"   🏷️ Метки: {label_stats}")

        return True

    except Exception as e:
        print(f"❌ Ошибка исправления БД: {e}")
        return False


def ensure_company_and_user():
    """Убеждаемся что есть компания и пользователь"""
    print("\n👥 ПРОВЕРКА КОМПАНИИ И ПОЛЬЗОВАТЕЛЯ")
    print("==================================")
    print("")

    try:
        # Проверяем есть ли компания
        conn = sqlite3.connect("checks.db")
        cur = conn.cursor()

        cur.execute("SELECT COUNT(*) FROM companies")
        company_count = cur.fetchone()[0]

        cur.execute("SELECT COUNT(*) FROM users")
        user_count = cur.fetchone()[0]

        conn.close()

        if company_count == 0:
            print("   🏢 Создаем компанию...")
            company_id = db.create_company("AI Check Analyzer", "ai_analyzer")
            print(f"   ✅ Компания создана (ID: {company_id})")
        else:
            print("   ✅ Компания уже существует")

        if user_count == 0:
            print("   👤 Создаем пользователя...")
            user_id = db.add_user("admin", "admin@example.com", 1, "admin123")
            print(f"   ✅ Пользователь создан (ID: {user_id})")
        else:
            print("   ✅ Пользователь уже существует")

        return True

    except Exception as e:
        print(f"❌ Ошибка создания компании/пользователя: {e}")
        return False


def main():
    """Главная функция"""
    print("🚀 УМНАЯ ИНИЦИАЛИЗАЦИЯ СИСТЕМЫ")
    print("=============================")
    print("")

    # 1. Проверяем статус БД
    db_status = check_database_status()

    if db_status:
        print("\n✅ БД уже содержит правильные данные")
        print("Система готова к работе!")
        return True

    # 2. Исправляем данные в БД
    if not fix_database_data():
        print("\n❌ Не удалось исправить данные")
        return False

    # 3. Убеждаемся что есть компания и пользователь
    if not ensure_company_and_user():
        print("\n❌ Не удалось создать компанию/пользователя")
        return False

    print("\n✅ СИСТЕМА ГОТОВА К РАБОТЕ!")
    print("БД не очищалась, данные исправлены")
    return True


if __name__ == "__main__":
    main()
