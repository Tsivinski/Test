#!/usr/bin/env python3
"""
Умная ИИ-система с автоматическим обучением и эталонами
"""

import json
import os
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Tuple

from src.utils.bank_templates_manager import BankTemplatesManager
from src.ml.multitask_model import MultiTaskNet

import src.db
from src.ml.enhanced_ai_analyzer import EnhancedAIAnalyzer


class SmartAISystem:
    """Умная ИИ-система с автоматическим обучением"""

    def __init__(self):
        self.analyzer = EnhancedAIAnalyzer()
        self.templates_manager = BankTemplatesManager()
        self.learning_threshold = 10  # Минимум чеков для обучения
        self.confidence_threshold = 0.8  # Порог для автоматического обучения

    def full_system_initialization(self) -> Dict[str, Any]:
        """Полная инициализация системы"""
        print("🚀 ПОЛНАЯ ИНИЦИАЛИЗАЦИЯ УМНОЙ ИИ-СИСТЕМЫ")
        print("=======================================")

        # 1. Очищаем и создаем БД
        self._initialize_database()

        # 2. Анализируем все чеки
        print("\n🤖 Анализируем все чеки с ИИ...")
        analysis_results = self.analyzer.batch_analyze_checks()

        # 3. Создаем эталоны автоматически
        print("\n🏦 Создаем эталоны автоматически...")
        templates_created = self.analyzer.create_templates_from_analysis(
            analysis_results
        )

        # 4. Сохраняем результаты в БД
        print("\n💾 Сохраняем результаты в БД...")
        saved_count = self._save_analysis_results(analysis_results)

        # 5. Обучаем ИИ если достаточно данных
        print("\n🧠 Обучаем ИИ модель...")
        training_success = self._train_ai_if_possible()

        # 6. Получаем сводку
        summary = self.analyzer.get_analysis_summary(analysis_results)

        return {
            "analysis_results": analysis_results,
            "templates_created": templates_created,
            "saved_count": saved_count,
            "training_success": training_success,
            "summary": summary,
            "system_ready": True,
        }

    def _initialize_database(self):
        """Инициализируем базу данных"""
        print("🗑️ Инициализируем базу данных...")

        # Удаляем старые файлы БД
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
            company_id = db.create_company(
                "Smart AI Check Analyzer", "smart_ai_analyzer"
            )
            user_id = db.add_user("admin", "admin@example.com", company_id, "admin123")
            print(
                f"   ✅ Создана компания (ID: {company_id}) и пользователь (ID: {user_id})"
            )
        except Exception as e:
            print(f"   ⚠️ Ошибка создания компании/пользователя: {e}")

    def _save_analysis_results(self, analysis_results: List[Dict[str, Any]]) -> int:
        """Сохраняем результаты анализа в БД"""
        saved_count = 0

        for result in analysis_results:
            if "error" in result:
                continue

            try:
                basic_analysis = result["basic_analysis"]
                ai_predictions = result["ai_predictions"]

                # Подготавливаем данные для сохранения
                check_data = {
                    "company_id": 1,
                    "user_id": 1,
                    "filename": result["filename"],
                    "file_path": None,
                    "issuer_bank": ai_predictions["bank"],
                    "status_operation": basic_analysis.get("status", "Неизвестно"),
                    "date_str": basic_analysis.get("date", ""),
                    "time_str": basic_analysis.get("time", ""),
                    "authenticity": result["verdict"],
                    "probability": ai_predictions["overall_confidence"],
                    "verdicts": result["verdict"],
                    "metadata": basic_analysis.get("metadata", {}),
                    "features": basic_analysis.get("features", {}),
                    "operation_dt": basic_analysis.get("operation_dt", ""),
                }

                # Сохраняем в БД
                db.save_check(**check_data)
                saved_count += 1
                print(f"   ✅ Сохранен {result['filename']}")

            except Exception as e:
                print(f"   ❌ Ошибка сохранения {result['filename']}: {e}")

        return saved_count

    def _train_ai_if_possible(self) -> bool:
        """Обучаем ИИ если достаточно данных"""
        try:
            # Получаем размеченные данные
            labeled_data = db.get_all_labeled()
            print(f"   📊 Найдено {len(labeled_data)} размеченных чеков")

            if len(labeled_data) < self.learning_threshold:
                print(
                    f"   ⚠️ Недостаточно данных для обучения (минимум {self.learning_threshold})"
                )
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

            if len(X_features_list) < self.learning_threshold:
                print(f"   ⚠️ Недостаточно валидных данных для обучения")
                return False

            # Обучаем модель
            print(f"   🎯 Обучаем на {len(X_features_list)} образцах...")
            multitask_model.train_multitask_model(X_features_list, y_list)
            print("   ✅ Модель обучена")

            return True

        except Exception as e:
            print(f"   ❌ Ошибка обучения: {e}")
            return False

    def analyze_new_check(self, check_path: str) -> Dict[str, Any]:
        """Анализируем новый чек с использованием обученной системы"""
        print(f"🔍 Анализируем новый чек: {check_path}")

        # 1. Полный ИИ-анализ
        analysis_result = self.analyzer.analyze_check(check_path)

        # 2. Если есть обученная модель, используем её
        try:
            if os.path.exists(multitask_model.MODEL_FILE):
                # Загружаем признаки
                basic_analysis = analysis_result["basic_analysis"]
                features = basic_analysis.get("features", {})

                # Создаем вектор признаков
                feature_vector = []
                for key in multitask_model.FEATURE_KEYS:
                    feature_vector.append(features.get(key, 0))

                # Получаем предсказания от обученной модели
                predictions = multitask_model.predict_multitask([feature_vector])

                # Обновляем результат с предсказаниями модели
                analysis_result["ml_predictions"] = (
                    predictions[0] if predictions else {}
                )

        except Exception as e:
            print(f"   ⚠️ Ошибка использования обученной модели: {e}")

        return analysis_result

    def auto_improve_system(self) -> Dict[str, Any]:
        """Автоматически улучшаем систему"""
        print("🔄 Автоматическое улучшение системы...")

        # 1. Анализируем все чеки заново
        analysis_results = self.analyzer.batch_analyze_checks()

        # 2. Находим чеки с высокой уверенностью для создания эталонов
        high_confidence_results = [
            r
            for r in analysis_results
            if r.get("ai_predictions", {}).get("bank_confidence", 0)
            >= self.confidence_threshold
        ]

        # 3. Создаем новые эталоны
        new_templates = self.analyzer.create_templates_from_analysis(
            high_confidence_results
        )

        # 4. Переобучаем модель если есть новые данные
        training_success = self._train_ai_if_possible()

        return {
            "analyzed_checks": len(analysis_results),
            "high_confidence_checks": len(high_confidence_results),
            "new_templates_created": new_templates,
            "retraining_success": training_success,
        }

    def get_system_status(self) -> Dict[str, Any]:
        """Получаем статус системы"""
        # Количество эталонов
        templates_count = len(self.templates_manager.templates_info)

        # Количество чеков в БД
        try:
            import sqlite3

            conn = sqlite3.connect("checks.db")
            cur = conn.cursor()
            cur.execute("SELECT COUNT(*) FROM checks")
            checks_count = cur.fetchone()[0]
            conn.close()
        except:
            checks_count = 0

        # Статус модели
        model_exists = os.path.exists(multitask_model.MODEL_FILE)

        return {
            "templates_count": templates_count,
            "checks_in_db": checks_count,
            "model_trained": model_exists,
            "system_ready": True,
        }


def main():
    """Запускаем умную ИИ-систему"""
    print("🧠 ЗАПУСК УМНОЙ ИИ-СИСТЕМЫ")
    print("=========================")

    system = SmartAISystem()

    # Полная инициализация
    results = system.full_system_initialization()

    print("\n🎯 РЕЗУЛЬТАТЫ ИНИЦИАЛИЗАЦИИ:")
    print("============================")
    print(f"✅ Проанализировано чеков: {len(results['analysis_results'])}")
    print(f"✅ Создано эталонов: {results['templates_created']}")
    print(f"✅ Сохранено в БД: {results['saved_count']}")
    print(f"✅ Модель обучена: {'Да' if results['training_success'] else 'Нет'}")

    summary = results["summary"]
    print(f"\n📊 СТАТИСТИКА:")
    print(f"   Успешность анализа: {summary['success_rate']:.2%}")
    print(f"   Средняя уверенность: {summary['average_confidence']:.2f}")
    print(f"   Высокая уверенность: {summary['high_confidence_count']}")

    print(f"\n🏦 Распределение по банкам:")
    for bank, count in summary["bank_distribution"].items():
        print(f"   {bank}: {count}")

    print(f"\n🎯 Распределение по вердиктам:")
    for verdict, count in summary["verdict_distribution"].items():
        print(f"   {verdict}: {count}")

    # Статус системы
    status = system.get_system_status()
    print(f"\n🔧 СТАТУС СИСТЕМЫ:")
    print(f"   Эталонов: {status['templates_count']}")
    print(f"   Чеков в БД: {status['checks_in_db']}")
    print(f"   Модель обучена: {'Да' if status['model_trained'] else 'Нет'}")

    print(f"\n🌐 СИСТЕМА ГОТОВА К РАБОТЕ!")
    print("URL: http://localhost:5050")
    print("Логин: admin, Пароль: admin123")


if __name__ == "__main__":
    main()
