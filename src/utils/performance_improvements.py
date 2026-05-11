# performance_improvements.py - Интеграция всех улучшений производительности
"""
Интеграционный модуль для всех улучшений производительности и качества системы.
Включает оптимизацию БД, кэширование, асинхронную обработку, улучшенные ML модели,
A/B тестирование, метрики, логирование и мониторинг здоровья.
"""

import asyncio
import logging
import threading
import time
from datetime import datetime
from typing import Any, Dict, Optional

from src.utils.ab_testing import (
    ABTestingManager,
    ABTestingPredictor,
    create_model_comparison_experiment,
    start_model_comparison,
)
from src.utils.async_processor import (
    AsyncFileProcessor,
    ProcessingManager,
    process_uploaded_file,
    setup_async_processing,
)
from src.utils.caching_system import (
    cached_data,
    cached_ml_model,
    data_cache,
    get_caching_stats,
    ml_cache,
    model_manager,
)
from src.utils.centralized_logging import (
    get_api_logger,
    get_app_logger,
    get_db_logger,
    get_ml_logger,
    setup_logging,
)

# Импорты всех модулей улучшений
from src.utils.database_optimizations import DatabaseOptimizer, optimize_existing_queries
from src.ml.enhanced_ml_model import (
    EnhancedMLModel,
    FeatureExtractor,
    load_enhanced_model,
    predict_enhanced,
    train_enhanced_model,
)
from src.monitoring.health_monitoring import (
    add_custom_health_check,
    get_health_status,
    setup_health_monitoring,
)
from src.monitoring.metrics_system import (
    alert_manager,
    dashboard,
    metrics_collector,
    setup_default_alerts,
    track_api_call,
    track_metric,
)

logger = logging.getLogger(__name__)


class PerformanceImprovementsManager:
    """Менеджер всех улучшений производительности"""

    def __init__(self):
        self.is_initialized = False
        self.startup_time = None
        self.initialization_errors = []

        # Компоненты системы
        self.db_optimizer = None
        self.async_processor = None
        self.health_monitor = None
        self.ab_manager = None

        # Логгеры
        self.app_logger = None
        self.api_logger = None
        self.ml_logger = None
        self.db_logger = None

    def initialize_all(self, config: Dict[str, Any] = None) -> bool:
        """Инициализирует все улучшения"""
        if self.is_initialized:
            return True

        self.startup_time = time.time()

        try:
            # 1. Настраиваем логирование
            self._setup_logging()

            # 2. Оптимизируем базу данных
            self._setup_database_optimizations()

            # 3. Настраиваем кэширование
            self._setup_caching()

            # 4. Настраиваем асинхронную обработку
            self._setup_async_processing()

            # 5. Настраиваем улучшенные ML модели
            self._setup_enhanced_ml()

            # 6. Настраиваем A/B тестирование
            self._setup_ab_testing()

            # 7. Настраиваем метрики и алерты
            self._setup_metrics_and_alerts()

            # 8. Настраиваем мониторинг здоровья
            self._setup_health_monitoring()

            self.is_initialized = True
            initialization_time = time.time() - self.startup_time

            self.app_logger.info(
                f"Performance improvements initialized in {initialization_time:.2f}s"
            )
            return True

        except Exception as e:
            self.initialization_errors.append(str(e))
            self.app_logger.error(f"Failed to initialize performance improvements: {e}")
            return False

    def _setup_logging(self):
        """Настраивает централизованное логирование"""
        try:
            setup_logging()
            self.app_logger = get_app_logger()
            self.api_logger = get_api_logger()
            self.ml_logger = get_ml_logger()
            self.db_logger = get_db_logger()

            self.app_logger.info("Centralized logging initialized")
        except Exception as e:
            self.initialization_errors.append(f"Logging setup failed: {e}")
            raise

    def _setup_database_optimizations(self):
        """Настраивает оптимизации базы данных"""
        try:
            self.db_optimizer = DatabaseOptimizer("checks.db")
            self.db_optimizer.create_optimized_indexes()
            self.db_optimizer.optimize_database()

            self.app_logger.info("Database optimizations applied")
        except Exception as e:
            self.initialization_errors.append(f"Database optimization failed: {e}")
            self.app_logger.error(f"Database optimization failed: {e}")

    def _setup_caching(self):
        """Настраивает систему кэширования"""
        try:
            # Кэширование уже инициализировано глобально
            self.app_logger.info("Caching system initialized")
        except Exception as e:
            self.initialization_errors.append(f"Caching setup failed: {e}")
            self.app_logger.error(f"Caching setup failed: {e}")

    def _setup_async_processing(self):
        """Настраивает асинхронную обработку"""
        try:
            # Асинхронная обработка будет запущена при первом использовании
            self.app_logger.info("Async processing system ready")
        except Exception as e:
            self.initialization_errors.append(f"Async processing setup failed: {e}")
            self.app_logger.error(f"Async processing setup failed: {e}")

    def _setup_enhanced_ml(self):
        """Настраивает улучшенные ML модели"""
        try:
            # Проверяем доступность улучшенной модели
            enhanced_available = load_enhanced_model()
            if enhanced_available:
                self.app_logger.info("Enhanced ML model loaded")
            else:
                self.app_logger.warning("Enhanced ML model not available")
        except Exception as e:
            self.initialization_errors.append(f"Enhanced ML setup failed: {e}")
            self.app_logger.error(f"Enhanced ML setup failed: {e}")

    def _setup_ab_testing(self):
        """Настраивает A/B тестирование"""
        try:
            # A/B тестирование инициализируется при первом использовании
            self.app_logger.info("A/B testing system ready")
        except Exception as e:
            self.initialization_errors.append(f"A/B testing setup failed: {e}")
            self.app_logger.error(f"A/B testing setup failed: {e}")

    def _setup_metrics_and_alerts(self):
        """Настраивает метрики и алерты"""
        try:
            setup_default_alerts()
            self.app_logger.info("Metrics and alerts system initialized")
        except Exception as e:
            self.initialization_errors.append(f"Metrics setup failed: {e}")
            self.app_logger.error(f"Metrics setup failed: {e}")

    def _setup_health_monitoring(self):
        """Настраивает мониторинг здоровья"""
        try:
            self.health_monitor = setup_health_monitoring()
            self.app_logger.info("Health monitoring started")
        except Exception as e:
            self.initialization_errors.append(f"Health monitoring setup failed: {e}")
            self.app_logger.error(f"Health monitoring setup failed: {e}")

    def get_system_status(self) -> Dict[str, Any]:
        """Получает статус всех систем"""
        status = {
            "initialized": self.is_initialized,
            "startup_time": self.startup_time,
            "initialization_errors": self.initialization_errors,
            "timestamp": datetime.now().isoformat(),
        }

        if self.is_initialized:
            # Статус кэширования
            status["caching"] = get_caching_stats()

            # Статус здоровья
            status["health"] = get_health_status()

            # Метрики системы
            status["metrics"] = dashboard.get_dashboard_data()

        return status

    def get_performance_metrics(self) -> Dict[str, Any]:
        """Получает метрики производительности"""
        if not self.is_initialized:
            return {"error": "System not initialized"}

        return {
            "caching_stats": get_caching_stats(),
            "health_status": get_health_status(),
            "system_metrics": dashboard.get_dashboard_data(),
            "database_stats": (
                self.db_optimizer.get_database_stats() if self.db_optimizer else {}
            ),
        }

    def optimize_system(self):
        """Выполняет оптимизацию системы"""
        if not self.is_initialized:
            return False

        try:
            # Оптимизируем базу данных
            if self.db_optimizer:
                self.db_optimizer.optimize_database()

            # Очищаем кэши
            ml_cache.clear()
            data_cache.cache.clear()

            # Проверяем здоровье системы
            health_status = get_health_status()

            self.app_logger.info("System optimization completed")
            return True

        except Exception as e:
            self.app_logger.error(f"System optimization failed: {e}")
            return False


# Глобальный менеджер улучшений
performance_manager = PerformanceImprovementsManager()


# Функции для интеграции с Flask
def initialize_performance_improvements(app, config: Dict[str, Any] = None):
    """Инициализирует все улучшения производительности для Flask приложения"""

    # Инициализируем менеджер
    success = performance_manager.initialize_all(config)

    if not success:
        app.logger.error("Failed to initialize performance improvements")
        return False

    # Настраиваем интеграцию с Flask
    try:
        # Асинхронная обработка
        from src.utils.async_processor import setup_async_processing

        setup_async_processing(app)

        # Health checks
        from src.monitoring.health_monitoring import create_health_endpoint

        create_health_endpoint(app)

        # Метрики
        from src.monitoring.metrics_system import track_api_call

        # Декораторы для отслеживания API
        def add_performance_tracking():
            """Добавляет отслеживание производительности к API endpoints"""

            # Обновляем существующие endpoints
            original_api_checks = app.view_functions.get("api_checks")
            if original_api_checks:
                app.view_functions["api_checks"] = track_api_call("checks")(
                    original_api_checks
                )

            original_api_stats = app.view_functions.get("api_stats")
            if original_api_stats:
                app.view_functions["api_stats"] = track_api_call("stats")(
                    original_api_stats
                )

        add_performance_tracking()

        app.logger.info("Performance improvements integrated with Flask")
        return True

    except Exception as e:
        app.logger.error(f"Failed to integrate performance improvements: {e}")
        return False


def get_enhanced_prediction(
    features: Dict[str, float], use_ab_testing: bool = False
) -> tuple:
    """Получает улучшенное предсказание"""
    if not performance_manager.is_initialized:
        # Fallback к базовой модели
        from src.ml.ml_model import predict_from_features_dict

        return predict_from_features_dict(features)

    try:
        if use_ab_testing:
            # Используем A/B тестирование
            from src.utils.ab_testing import ab_predictor

            prediction, probability, variant = ab_predictor.predict_with_ab_testing(
                features
            )
            return prediction, probability
        else:
            # Используем улучшенную модель
            return predict_enhanced(features)
    except Exception as e:
        performance_manager.app_logger.error(f"Enhanced prediction failed: {e}")
        # Fallback к базовой модели
        from src.ml.ml_model import predict_from_features_dict

        return predict_from_features_dict(features)


def get_system_performance_report() -> Dict[str, Any]:
    """Получает отчет о производительности системы"""
    if not performance_manager.is_initialized:
        return {"error": "Performance improvements not initialized"}

    return {
        "system_status": performance_manager.get_system_status(),
        "performance_metrics": performance_manager.get_performance_metrics(),
        "recommendations": _generate_performance_recommendations(),
    }


def _generate_performance_recommendations() -> list:
    """Генерирует рекомендации по производительности"""
    recommendations = []

    try:
        # Проверяем кэширование
        caching_stats = get_caching_stats()
        if caching_stats["ml_cache"]["hit_rate"] < 0.5:
            recommendations.append(
                "ML cache hit rate is low - consider increasing cache size"
            )

        # Проверяем здоровье системы
        health_status = get_health_status()
        if health_status["overall_status"] != "healthy":
            recommendations.append(
                "System health issues detected - check logs for details"
            )

        # Проверяем метрики
        metrics = dashboard.get_dashboard_data()
        if "api.checks.duration" in metrics and metrics["api.checks.duration"] > 5.0:
            recommendations.append(
                "API response time is high - consider database optimization"
            )

    except Exception as e:
        recommendations.append(f"Error generating recommendations: {e}")

    return recommendations


# Функции для мониторинга
def start_performance_monitoring():
    """Запускает мониторинг производительности"""
    if not performance_manager.is_initialized:
        return False

    try:
        # Запускаем мониторинг здоровья
        if performance_manager.health_monitor:
            performance_manager.health_monitor.start_monitoring()

        # Запускаем проверку алертов
        from src.monitoring.metrics_system import check_alerts

        check_alerts()

        performance_manager.app_logger.info("Performance monitoring started")
        return True

    except Exception as e:
        performance_manager.app_logger.error(
            f"Failed to start performance monitoring: {e}"
        )
        return False


def stop_performance_monitoring():
    """Останавливает мониторинг производительности"""
    try:
        if performance_manager.health_monitor:
            performance_manager.health_monitor.stop_monitoring()

        performance_manager.app_logger.info("Performance monitoring stopped")
        return True

    except Exception as e:
        performance_manager.app_logger.error(
            f"Failed to stop performance monitoring: {e}"
        )
        return False


# CLI функции для управления
def run_performance_optimization():
    """Запускает оптимизацию производительности"""
    if not performance_manager.is_initialized:
        print("Performance improvements not initialized")
        return False

    print("Starting performance optimization...")
    success = performance_manager.optimize_system()

    if success:
        print("Performance optimization completed successfully")
    else:
        print("Performance optimization failed")

    return success


def show_performance_report():
    """Показывает отчет о производительности"""
    if not performance_manager.is_initialized:
        print("Performance improvements not initialized")
        return

    report = get_system_performance_report()

    print("=== Performance Report ===")
    print(f"Initialized: {report['system_status']['initialized']}")
    print(f"Startup Time: {report['system_status']['startup_time']:.2f}s")

    if "performance_metrics" in report:
        metrics = report["performance_metrics"]

        print("\n=== Caching Stats ===")
        caching = metrics.get("caching_stats", {})
        if "ml_cache" in caching:
            ml_cache_stats = caching["ml_cache"]
            print(f"ML Cache Hit Rate: {ml_cache_stats.get('hit_rate', 0):.2%}")
            print(f"ML Cache Entries: {ml_cache_stats.get('entries_count', 0)}")

        print("\n=== Health Status ===")
        health = metrics.get("health_status", {})
        print(f"Overall Status: {health.get('overall_status', 'unknown')}")
        print(f"Uptime: {health.get('uptime_seconds', 0):.0f}s")

        print("\n=== Recommendations ===")
        recommendations = report.get("recommendations", [])
        for i, rec in enumerate(recommendations, 1):
            print(f"{i}. {rec}")


if __name__ == "__main__":
    # CLI для тестирования
    import sys

    if len(sys.argv) > 1:
        command = sys.argv[1]

        if command == "init":
            success = performance_manager.initialize_all()
            print(f"Initialization: {'Success' if success else 'Failed'}")

        elif command == "optimize":
            run_performance_optimization()

        elif command == "report":
            show_performance_report()

        elif command == "monitor":
            start_performance_monitoring()

        else:
            print("Unknown command. Use: init, optimize, report, monitor")
    else:
        print("Performance Improvements Manager")
        print("Commands: init, optimize, report, monitor")
