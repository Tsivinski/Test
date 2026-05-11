#!/usr/bin/env python3
"""
Финальное обучение ИИ с полной инициализацией
"""

import json
import os
import sqlite3
from pathlib import Path

import advanced_parser
import ml_model

import src.db


def initialize_system():
    """Инициализируем систему"""
    print("🚀 ИНИЦИАЛИЗАЦИЯ СИСТЕМЫ")
    print("=======================")
    print("")

    # Очищаем и создаем БД
    db_files = ["checks.db", "data/checks.db"]
    for db_file in db_files:
        if os.path.exists(db_file):
            os.remove(db_file)
            print(f"   ✅ Удален {db_file}")

    # Создаем новую БД
    db.init_db()
    print("   ✅ Создана новая база данных")

    # Создаем компанию и пользователя
    try:
        company_id = db.create_company("AI Check Analyzer", "ai_analyzer")
        user_id = db.add_user("admin", "admin@example.com", company_id, "admin123")
        print(
            f"   ✅ Создана компания (ID: {company_id}) и пользователь (ID: {user_id})"
        )
    except Exception as e:
        print(f"   ⚠️ Ошибка создания компании/пользователя: {e}")


def analyze_and_save_checks():
    """Анализируем и сохраняем чеки"""
    print("\n🤖 АНАЛИЗ И СОХРАНЕНИЕ ЧЕКОВ")
    print("============================")
    print("")

    uploads_dir = Path("uploads")
    if not uploads_dir.exists():
        print("❌ Папка uploads не найдена")
        return 0

    pdf_files = list(uploads_dir.glob("*.pdf"))
    print(f"📄 Найдено {len(pdf_files)} PDF файлов")

    saved_count = 0

    for i, pdf_file in enumerate(pdf_files, 1):
        print(f"   🔍 Анализируем {i}/{len(pdf_files)}: {pdf_file.name}")

        try:
            # Анализируем чек
            parser = advanced_parser.AdvancedCheckParser()
            result = parser.extract_all_data(str(pdf_file))

            if result and "error" not in result:
                # Определяем банк по названию файла
                filename = pdf_file.name
                if "sber" in filename.lower():
                    bank = "Сбербанк"
                    label = 1
                    auth = "Original"
                elif "tbank" in filename.lower():
                    bank = "Т-Банк"
                    label = 1
                    auth = "Original"
                elif "vtb" in filename.lower():
                    bank = "ВТБ"
                    label = 1
                    auth = "Original"
                elif "alfa" in filename.lower():
                    bank = "Альфабанк"
                    label = 1
                    auth = "Original"
                elif "psb" in filename.lower():
                    bank = "ПСБ"
                    label = 1
                    auth = "Original"
                elif "raufazen" in filename.lower():
                    bank = "Райффайзен"
                    label = 1
                    auth = "Original"
                else:
                    bank = "Неизвестно"
                    label = 0
                    auth = "Fake"

                # Сохраняем в БД
                check_data = {
                    "company_id": 1,
                    "user_id": 1,
                    "filename": filename,
                    "file_path": None,
                    "issuer_bank": bank,
                    "status_operation": result.get("status", "Неизвестно"),
                    "date_str": result.get("date", ""),
                    "time_str": result.get("time", ""),
                    "authenticity": auth,
                    "probability": 0.5,
                    "verdicts": auth,
                    "metadata": result.get("metadata", {}),
                    "features": result.get("features", {}),
                    "operation_dt": result.get("operation_dt", ""),
                }

                db.save_check(**check_data)

                # Обновляем метку
                try:
                    import sqlite3

                    conn = sqlite3.connect("checks.db")
                    cur = conn.cursor()
                    cur.execute(
                        "UPDATE checks SET label = ? WHERE filename = ?",
                        (label, filename),
                    )
                    conn.commit()
                    conn.close()
                except:
                    pass

                print(f"      ✅ Сохранен: {bank} -> {auth}")
                saved_count += 1

            else:
                print(f"      ❌ Ошибка анализа")

        except Exception as e:
            print(f"      ❌ Ошибка: {e}")

    print(f"\n💾 Сохранено {saved_count} чеков в БД")
    return saved_count


def train_ai_model():
    """Обучаем ИИ модель"""
    print("\n🧠 ОБУЧЕНИЕ ИИ МОДЕЛИ")
    print("====================")
    print("")

    try:
        conn = sqlite3.connect("checks.db")
        cur = conn.cursor()

        # Получаем все чеки с их данными
        cur.execute(
            """
            SELECT id, filename, issuer_bank, metadata_json, features_json, label
            FROM checks
            ORDER BY id
        """
        )

        rows = cur.fetchall()
        conn.close()

        print(f"📄 Найдено {len(rows)} чеков в БД")

        # Подготавливаем данные для обучения
        X_features_list = []
        y_list = []

        for row in rows:
            check_id, filename, issuer_bank, metadata_json, features_json, label = row

            try:
                # Парсим features_json
                if features_json:
                    features_data = json.loads(features_json)
                else:
                    features_data = {}

                # Создаем вектор признаков
                feature_vector = []
                for key in ml_model.FEATURE_KEYS:
                    feature_vector.append(features_data.get(key, 0))

                X_features_list.append(feature_vector)
                y_list.append(label)

                print(f"   ✅ {filename}: {issuer_bank} -> {label}")

            except Exception as e:
                print(f"   ❌ Ошибка обработки {filename}: {e}")
                continue

        print(f"\n📊 ПОДГОТОВЛЕНО ДАННЫХ:")
        print(f"   Образцов: {len(X_features_list)}")
        print(f"   Оригиналов: {sum(y_list)}")
        print(f"   Подделок: {len(y_list) - sum(y_list)}")

        if len(X_features_list) < 5:
            print(
                f"❌ Недостаточно данных для обучения (минимум 5, найдено {len(X_features_list)})"
            )
            return False

        # Обучаем модель
        print(f"\n🎯 Обучаем модель...")
        # Преобразуем данные в правильный формат
        X_dict_list = []
        for features in X_features_list:
            feature_dict = {}
            for i, key in enumerate(ml_model.FEATURE_KEYS):
                feature_dict[key] = features[i]
            X_dict_list.append(feature_dict)

        ml_model.train_model(X_dict_list, y_list, progress_callback=None)

        print("✅ Модель успешно обучена!")
        return True

    except Exception as e:
        print(f"❌ Ошибка обучения: {e}")
        return False


def test_predictions():
    """Тестируем предсказания"""
    print("\n🧪 ТЕСТИРОВАНИЕ ПРЕДСКАЗАНИЙ")
    print("==========================")
    print("")

    test_files = [
        "uploads/sber_01.pdf",
        "uploads/tbank_01.pdf",
        "uploads/vtb_01.pdf",
        "uploads/ozon_01.pdf",
    ]

    for file_path in test_files:
        if not os.path.exists(file_path):
            continue

        print(f"🔍 Тестируем {os.path.basename(file_path)}:")

        try:
            # Анализируем чек
            parser = advanced_parser.AdvancedCheckParser()
            result = parser.extract_all_data(file_path)

            if result and "error" not in result:
                # Создаем вектор признаков
                features = result.get("features", {})
                feature_vector = []
                for key in ml_model.FEATURE_KEYS:
                    feature_vector.append(features.get(key, 0))

                # Получаем предсказания
                predictions = ml_model.predict_from_features_dict(features)

                print(
                    f"   🎯 Предсказание: {predictions.get('authenticity', 'Неизвестно')}"
                )
                print(f"   📊 Вероятность: {predictions.get('probability', 0):.3f}")

            else:
                print(f"   ❌ Ошибка анализа чека")

        except Exception as e:
            print(f"   ❌ Ошибка тестирования: {e}")

        print("")


def show_final_stats():
    """Показываем финальную статистику"""
    print("\n📊 ФИНАЛЬНАЯ СТАТИСТИКА")
    print("=====================")

    try:
        conn = sqlite3.connect("checks.db")
        cur = conn.cursor()

        # Общая статистика
        cur.execute("SELECT COUNT(*) FROM checks")
        total_count = cur.fetchone()[0]

        # Статистика по меткам
        cur.execute("SELECT label, COUNT(*) FROM checks GROUP BY label")
        label_stats = dict(cur.fetchall())

        # Статистика по банкам
        cur.execute("SELECT issuer_bank, COUNT(*) FROM checks GROUP BY issuer_bank")
        bank_stats = dict(cur.fetchall())

        conn.close()

        print(f"📄 Всего чеков: {total_count}")
        print(f"🏷️ Оригиналов: {label_stats.get(1, 0)}")
        print(f"🏷️ Подделок: {label_stats.get(0, 0)}")

        print(f"\n🏦 Распределение по банкам:")
        for bank, count in bank_stats.items():
            print(f"   {bank}: {count}")

    except Exception as e:
        print(f"❌ Ошибка получения статистики: {e}")


def main():
    """Главная функция"""
    print("🚀 ФИНАЛЬНОЕ ОБУЧЕНИЕ ИИ")
    print("=======================")
    print("")

    # 1. Инициализируем систему
    initialize_system()

    # 2. Анализируем и сохраняем чеки
    saved_count = analyze_and_save_checks()

    if saved_count == 0:
        print("❌ Нет чеков для обучения")
        return

    # 3. Обучаем ИИ модель
    training_success = train_ai_model()

    if not training_success:
        print("❌ Обучение не удалось")
        return

    # 4. Тестируем предсказания
    test_predictions()

    # 5. Показываем финальную статистику
    show_final_stats()

    print("\n✅ ОБУЧЕНИЕ ИИ ЗАВЕРШЕНО!")
    print("Система готова к работе")


if __name__ == "__main__":
    main()
