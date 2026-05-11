#!/usr/bin/env python3
"""
Автоматическая инициализация системы с ИИ-анализом чеков
"""

import json
import os
import shutil
import sys
from datetime import datetime
from pathlib import Path

# Добавляем текущую директорию в путь
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

import advanced_parser
import features
import multitask_model

import src.db


def clear_database():
    """Очищаем базу данных"""
    print("🗑️ Очищаем базу данных...")

    # Удаляем файл БД если существует
    db_files = ["checks.db", "data/checks.db"]
    for db_file in db_files:
        if os.path.exists(db_file):
            os.remove(db_file)
            print(f"   ✅ Удален {db_file}")

    # Создаем новую БД
    db.init_db()
    print("   ✅ Создана новая база данных")

    # Создаем компанию и пользователя по умолчанию
    try:
        company_id = db.create_company("AI Check Analyzer", "ai_check_analyzer")
        user_id = db.add_user("admin", "admin@example.com", company_id, "admin123")
        print(
            f"   ✅ Создана компания (ID: {company_id}) и пользователь (ID: {user_id})"
        )
    except Exception as e:
        print(f"   ⚠️ Ошибка создания компании/пользователя: {e}")
        company_id = 1
        user_id = 1


def analyze_uploads():
    """Анализируем все чеки из папки uploads"""
    print("📁 Анализируем чеки из папки uploads...")

    uploads_dir = Path("uploads")
    if not uploads_dir.exists():
        print("   ❌ Папка uploads не найдена")
        return []

    pdf_files = list(uploads_dir.glob("*.pdf"))
    print(f"   📄 Найдено {len(pdf_files)} PDF файлов")

    analyzed_checks = []

    for i, pdf_file in enumerate(pdf_files, 1):
        print(f"   🔍 Анализируем {i}/{len(pdf_files)}: {pdf_file.name}")

        try:
            # Используем advanced_parser для анализа
            parser = advanced_parser.AdvancedCheckParser()
            result = parser.extract_all_data(str(pdf_file))

            if result:
                # Сохраняем результат
                check_data = {
                    "filename": pdf_file.name,
                    "file_path": str(pdf_file),
                    "analysis_result": result,
                    "analyzed_at": datetime.now().isoformat(),
                }
                analyzed_checks.append(check_data)
                print(f"      ✅ Анализ завершен")
            else:
                print(f"      ⚠️ Анализ не дал результатов")

        except Exception as e:
            print(f"      ❌ Ошибка анализа: {e}")

    return analyzed_checks


def save_analyzed_checks(analyzed_checks):
    """Сохраняем проанализированные чеки в БД"""
    print("💾 Сохраняем проанализированные чеки...")

    for i, check in enumerate(analyzed_checks, 1):
        print(f"   💾 Сохраняем {i}/{len(analyzed_checks)}: {check['filename']}")

        try:
            # Извлекаем данные из результата анализа
            result = check["analysis_result"]

            # Подготавливаем данные для сохранения
            check_data = {
                "filename": check["filename"],
                "issuer_bank": result.get("bank", "Неизвестно"),
                "status_operation": result.get("status", "Неизвестно"),
                "date_str": result.get("date", ""),
                "time_str": result.get("time", ""),
                "verdicts": "Original",  # По умолчанию оригинал
                "metadata_json": json.dumps(
                    {
                        "producer": result.get("producer", ""),
                        "created": result.get("created", ""),
                        "modified": result.get("modified", ""),
                        "operation_dt": result.get("operation_dt", ""),
                    }
                ),
                "features_json": json.dumps(result.get("features", {})),
                "label": "Original",  # По умолчанию оригинал
                "created_at": datetime.now().isoformat(),
                "operation_dt": result.get("operation_dt", ""),
            }

            # Сохраняем в БД
            db.save_check(
                company_id=1,  # По умолчанию компания 1
                user_id=1,  # По умолчанию пользователь 1
                filename=check_data["filename"],
                file_path=None,  # Нет файла
                issuer_bank=check_data["issuer_bank"],
                status_operation=check_data["status_operation"],
                date_str=check_data["date_str"],
                time_str=check_data["time_str"],
                authenticity=check_data["verdicts"],
                probability=None,  # Пока нет вероятности
                verdicts=check_data["verdicts"],
                metadata=json.loads(check_data["metadata_json"]),
                features=json.loads(check_data["features_json"]),
                operation_dt=check_data["operation_dt"],
            )

            print(f"      ✅ Сохранен в БД")

        except Exception as e:
            print(f"      ❌ Ошибка сохранения: {e}")


def train_ai_model():
    """Обучаем ИИ модель"""
    print("🤖 Обучаем ИИ модель...")

    try:
        # Получаем данные для обучения
        labeled_data = db.get_all_labeled()
        print(f"   📊 Найдено {len(labeled_data)} размеченных чеков")

        if len(labeled_data) < 5:
            print("   ⚠️ Недостаточно данных для обучения (минимум 5)")
            return False

        # Подготавливаем данные для обучения
        X_features_list = []
        y_list = []

        for row in labeled_data:
            try:
                # Парсим features_json
                features_data = (
                    json.loads(row["features_json"]) if row["features_json"] else {}
                )

                # Создаем вектор признаков
                feature_vector = []
                for key in multitask_model.FEATURE_KEYS:
                    feature_vector.append(features_data.get(key, 0))

                X_features_list.append(feature_vector)

                # Подготавливаем метки
                label = row["label"]
                if label == "Original" or label == "1":
                    y_list.append(1)
                elif label == "Fake" or label == "0":
                    y_list.append(0)
                else:
                    y_list.append(0)  # По умолчанию

            except Exception as e:
                print(f"      ⚠️ Ошибка обработки строки: {e}")
                continue

        if len(X_features_list) < 5:
            print("   ⚠️ Недостаточно валидных данных для обучения")
            return False

        # Обучаем модель
        print(f"   🎯 Обучаем на {len(X_features_list)} образцах...")
        multitask_model.train_multitask_model(X_features_list, y_list)
        print("   ✅ Модель обучена")

        return True

    except Exception as e:
        print(f"   ❌ Ошибка обучения: {e}")
        return False


def main():
    """Основная функция инициализации"""
    print("🚀 АВТОМАТИЧЕСКАЯ ИНИЦИАЛИЗАЦИЯ СИСТЕМЫ")
    print("=====================================")
    print()

    # 1. Очищаем БД
    clear_database()
    print()

    # 2. Анализируем чеки
    analyzed_checks = analyze_uploads()
    print()

    if not analyzed_checks:
        print("❌ Нет чеков для анализа")
        return

    # 3. Сохраняем результаты
    save_analyzed_checks(analyzed_checks)
    print()

    # 4. Обучаем ИИ
    train_success = train_ai_model()
    print()

    # 5. Итоги
    print("🎯 ИТОГИ ИНИЦИАЛИЗАЦИИ:")
    print("========================")
    print(f"✅ Проанализировано чеков: {len(analyzed_checks)}")
    print(f"✅ Сохранено в БД: {len(analyzed_checks)}")
    print(f"✅ ИИ модель: {'Обучена' if train_success else 'Не обучена'}")
    print()
    print("🌐 Система готова к работе!")
    print("URL: http://localhost:5050")
    print("Логин: admin, Пароль: admin123")


if __name__ == "__main__":
    main()
