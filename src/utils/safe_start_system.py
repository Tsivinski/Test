#!/usr/bin/env python3
"""
Безопасный запуск системы без очистки БД
"""

import os
import sys


def safe_start_system():
    """Безопасный запуск системы"""
    print("🚀 БЕЗОПАСНЫЙ ЗАПУСК СИСТЕМЫ")
    print("===========================")
    print("")

    # 1. Проверяем есть ли БД
    if os.path.exists("checks.db"):
        print("✅ База данных найдена")

        # Проверяем содержимое
        try:
            import sqlite3

            conn = sqlite3.connect("checks.db")
            cur = conn.cursor()

            cur.execute("SELECT COUNT(*) FROM checks")
            count = cur.fetchone()[0]

            cur.execute("SELECT issuer_bank, COUNT(*) FROM checks GROUP BY issuer_bank")
            bank_stats = dict(cur.fetchall())

            conn.close()

            print(f"📄 Записей в БД: {count}")
            print(f"🏦 Банки: {bank_stats}")

            # Если есть данные и они правильные - используем их
            if count > 0 and any(bank != "Неизвестно" for bank in bank_stats.keys()):
                print("✅ БД содержит правильные данные")
                return True
            else:
                print("⚠️ БД содержит неполные данные, исправляем...")
                # Запускаем умную инициализацию
                import smart_init_system

                return smart_init_system.main()

        except Exception as e:
            print(f"❌ Ошибка проверки БД: {e}")
            return False
    else:
        print("❌ База данных не найдена")
        print("Запускаем полную инициализацию...")
        # Запускаем умную инициализацию
        import smart_init_system

        return smart_init_system.main()


def start_web_server():
    """Запускаем веб-сервер"""
    print("\n🌐 ЗАПУСК ВЕБ-СЕРВЕРА")
    print("===================")
    print("")

    try:
        import app

        print("✅ Веб-сервер запущен на http://localhost:5050")
        print("👤 Логин: admin, Пароль: admin123")
        app.app.run(host="0.0.0.0", port=5050, debug=True)
    except Exception as e:
        print(f"❌ Ошибка запуска веб-сервера: {e}")
        return False


def main():
    """Главная функция"""
    print("🚀 БЕЗОПАСНЫЙ ЗАПУСК СИСТЕМЫ")
    print("===========================")
    print("")

    # 1. Безопасно инициализируем систему
    if not safe_start_system():
        print("❌ Не удалось инициализировать систему")
        return False

    print("\n✅ СИСТЕМА ГОТОВА К РАБОТЕ!")
    print("БД не была очищена")

    # 2. Запускаем веб-сервер
    start_web_server()


if __name__ == "__main__":
    main()
