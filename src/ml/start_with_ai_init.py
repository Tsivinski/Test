#!/usr/bin/env python3
"""
Запуск веб-сервера с автоматической инициализацией ИИ
"""

import os
import subprocess
import sys
import time
from pathlib import Path


def main():
    """Запускаем веб-сервер с автоматической инициализацией"""
    print("🚀 ЗАПУСК СИСТЕМЫ С АВТОМАТИЧЕСКОЙ ИНИЦИАЛИЗАЦИЕЙ ИИ")
    print("=================================================")
    print()

    # 1. Запускаем автоматическую инициализацию
    print("🤖 Запускаем автоматическую инициализацию ИИ...")
    try:
        result = subprocess.run(
            [sys.executable, "auto_init_system.py"], capture_output=True, text=True
        )
        if result.returncode == 0:
            print("✅ Инициализация завершена успешно")
            print(result.stdout)
        else:
            print("❌ Ошибка инициализации:")
            print(result.stderr)
            return
    except Exception as e:
        print(f"❌ Ошибка запуска инициализации: {e}")
        return

    print()
    print("🌐 Запускаем веб-сервер...")

    # 2. Запускаем веб-сервер
    try:
        subprocess.run([sys.executable, "app.py"])
    except KeyboardInterrupt:
        print("\n🛑 Сервер остановлен пользователем")
    except Exception as e:
        print(f"❌ Ошибка запуска сервера: {e}")


if __name__ == "__main__":
    main()
