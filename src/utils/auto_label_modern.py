#!/usr/bin/env python3
"""
Автоматическая разметка чеков для обучения модели
"""

import json
import sys
import time

import requests


def get_checks():
    """Получаем список чеков"""
    try:
        response = requests.get(
            "http://localhost:5050/api/checks?page=1&page_size=100",
            auth=("admin", "admin123"),
        )
        if response.status_code == 200:
            data = response.json()
            return data.get("checks", [])
        else:
            print(f"❌ Ошибка получения чеков: {response.status_code}")
            return []
    except Exception as e:
        print(f"❌ Ошибка подключения: {e}")
        return []


def label_check(check_id, label):
    """Размечаем чек"""
    try:
        response = requests.post(
            "http://localhost:5050/label",
            json={"id": check_id, "label": label},
            auth=("admin", "admin123"),
        )
        if response.status_code == 200:
            return True
        else:
            print(f"❌ Ошибка разметки чека {check_id}: {response.status_code}")
            return False
    except Exception as e:
        print(f"❌ Ошибка разметки чека {check_id}: {e}")
        return False


def auto_label_checks():
    """Автоматическая разметка на основе вердиктов"""
    print("🤖 АВТОМАТИЧЕСКАЯ РАЗМЕТКА ЧЕКОВ")
    print("================================")

    checks = get_checks()
    if not checks:
        print("❌ Нет чеков для разметки")
        return

    print(f"📊 Найдено {len(checks)} чеков")

    labeled_count = 0

    for check in checks:
        check_id = check["id"]
        verdicts = check.get("verdicts", "")

        # Определяем метку на основе вердиктов
        if "Original" in verdicts:
            label = 1  # Оригинал
        elif "Suspicious" in verdicts or "Fake" in verdicts:
            label = 0  # Подделка
        else:
            # Если вердиктов нет, используем эвристику
            if check.get("issuer_bank") and check.get("date") and check.get("time"):
                label = 1  # Если есть все данные, считаем оригиналом
            else:
                label = 0  # Иначе подделкой

        # Размечаем чек
        if label_check(check_id, label):
            label_text = "Оригинал" if label == 1 else "Подделка"
            print(f"✅ Чек {check_id}: {label_text}")
            labeled_count += 1
        else:
            print(f"❌ Не удалось разметить чек {check_id}")

        time.sleep(0.1)  # Небольшая пауза

    print(f"\n🎯 РЕЗУЛЬТАТ:")
    print(f"   Размечено чеков: {labeled_count}")
    print(f"   Всего чеков: {len(checks)}")


if __name__ == "__main__":
    auto_label_checks()
