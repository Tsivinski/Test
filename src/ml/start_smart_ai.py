#!/usr/bin/env python3
"""
Запуск умной ИИ-системы с автоматическим обучением
"""

import os
import sys
import time
from pathlib import Path


def main():
    """Запускаем умную ИИ-систему"""
    print("🚀 ЗАПУСК УМНОЙ ИИ-СИСТЕМЫ")
    print("===========================")
    print("")

    # Проверяем наличие необходимых файлов
    required_files = [
        "smart_ai_system.py",
        "enhanced_ai_analyzer.py",
        "bank_templates_manager.py",
        "advanced_parser.py",
        "multitask_model.py",
        "db.py",
    ]

    missing_files = []
    for file in required_files:
        if not os.path.exists(file):
            missing_files.append(file)

    if missing_files:
        print("❌ ОТСУТСТВУЮТ НЕОБХОДИМЫЕ ФАЙЛЫ:")
        for file in missing_files:
            print(f"   - {file}")
        print("\nУбедитесь, что все файлы созданы!")
        return False

    print("✅ Все необходимые файлы найдены")
    print("")

    # Импортируем и запускаем умную систему
    try:
        print("🤖 Инициализируем умную ИИ-систему...")
        from src.ml.smart_ai_system import SmartAISystem

        system = SmartAISystem()

        print("🧠 Запускаем полную инициализацию...")
        results = system.full_system_initialization()

        print("\n" + "=" * 50)
        print("🎯 РЕЗУЛЬТАТЫ УМНОЙ ИИ-СИСТЕМЫ")
        print("=" * 50)

        # Показываем результаты
        print(f"✅ Проанализировано чеков: {len(results['analysis_results'])}")
        print(f"✅ Создано эталонов: {results['templates_created']}")
        print(f"✅ Сохранено в БД: {results['saved_count']}")
        print(f"✅ Модель обучена: {'Да' if results['training_success'] else 'Нет'}")

        summary = results["summary"]
        print(f"\n📊 СТАТИСТИКА АНАЛИЗА:")
        print(f"   Успешность: {summary['success_rate']:.2%}")
        print(f"   Средняя уверенность: {summary['average_confidence']:.2f}")
        print(f"   Высокая уверенность: {summary['high_confidence_count']}")
        print(f"   Низкая уверенность: {summary['low_confidence_count']}")

        print(f"\n🏦 РАСПРЕДЕЛЕНИЕ ПО БАНКАМ:")
        for bank, count in summary["bank_distribution"].items():
            print(f"   {bank}: {count}")

        print(f"\n🎯 РАСПРЕДЕЛЕНИЕ ПО ВЕРДИКТАМ:")
        for verdict, count in summary["verdict_distribution"].items():
            print(f"   {verdict}: {count}")

        # Статус системы
        status = system.get_system_status()
        print(f"\n🔧 СТАТУС СИСТЕМЫ:")
        print(f"   Эталонов: {status['templates_count']}")
        print(f"   Чеков в БД: {status['checks_in_db']}")
        print(f"   Модель обучена: {'Да' if status['model_trained'] else 'Нет'}")

        print(f"\n🌐 СИСТЕМА ГОТОВА К РАБОТЕ!")
        print("=" * 50)
        print("URL: http://localhost:5050")
        print("Логин: admin")
        print("Пароль: admin123")
        print("=" * 50)

        # Запускаем веб-сервер
        print("\n🌐 Запускаем веб-сервер...")
        import app

        app.app.run(host="0.0.0.0", port=5050, debug=True)

    except ImportError as e:
        print(f"❌ Ошибка импорта: {e}")
        print("Убедитесь, что все модули созданы правильно!")
        return False
    except Exception as e:
        print(f"❌ Ошибка запуска: {e}")
        return False


if __name__ == "__main__":
    success = main()
    if not success:
        sys.exit(1)
