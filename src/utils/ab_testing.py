# ab_testing.py - A/B тестирование ML моделей
import json
import logging
import random
import time
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta
from enum import Enum
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

logger = logging.getLogger(__name__)


class ExperimentStatus(Enum):
    DRAFT = "draft"
    RUNNING = "running"
    PAUSED = "paused"
    COMPLETED = "completed"
    CANCELLED = "cancelled"


class TrafficSplit(Enum):
    EQUAL = "equal"
    WEIGHTED = "weighted"
    CUSTOM = "custom"


@dataclass
class ModelVariant:
    """Вариант модели для A/B тестирования"""

    name: str
    model_type: str  # "basic", "enhanced", "multitask"
    weight: float = 0.5
    config: Dict[str, Any] = None
    is_active: bool = True

    def __post_init__(self):
        if self.config is None:
            self.config = {}


@dataclass
class ExperimentResult:
    """Результат эксперимента"""

    variant_name: str
    total_predictions: int
    correct_predictions: int
    accuracy: float
    avg_confidence: float
    processing_time_ms: float
    error_rate: float
    last_updated: datetime


@dataclass
class ABExperiment:
    """A/B эксперимент"""

    experiment_id: str
    name: str
    description: str
    status: ExperimentStatus
    traffic_split: TrafficSplit
    variants: List[ModelVariant]
    start_date: datetime
    end_date: Optional[datetime] = None
    target_accuracy: float = 0.0
    min_sample_size: int = 100
    confidence_level: float = 0.95
    results: Dict[str, ExperimentResult] = None

    def __post_init__(self):
        if self.results is None:
            self.results = {}


class ABTestingManager:
    """Менеджер A/B тестирования"""

    def __init__(self, experiments_dir: str = "experiments"):
        self.experiments_dir = Path(experiments_dir)
        self.experiments_dir.mkdir(exist_ok=True)

        self.active_experiments: Dict[str, ABExperiment] = {}
        self.experiment_results: Dict[str, Dict[str, ExperimentResult]] = {}

        # Загружаем существующие эксперименты
        self._load_experiments()

    def _load_experiments(self):
        """Загружает эксперименты из файлов"""
        for exp_file in self.experiments_dir.glob("*.json"):
            try:
                with open(exp_file, "r") as f:
                    exp_data = json.load(f)
                    experiment = self._dict_to_experiment(exp_data)
                    self.active_experiments[experiment.experiment_id] = experiment
            except Exception as e:
                logger.error(f"Error loading experiment {exp_file}: {e}")

    def _dict_to_experiment(self, data: Dict) -> ABExperiment:
        """Конвертирует словарь в эксперимент"""
        # Конвертируем строки в enum
        data["status"] = ExperimentStatus(data["status"])
        data["traffic_split"] = TrafficSplit(data["traffic_split"])

        # Конвертируем варианты
        variants = []
        for var_data in data.get("variants", []):
            variants.append(ModelVariant(**var_data))
        data["variants"] = variants

        # Конвертируем даты
        if data.get("start_date"):
            data["start_date"] = datetime.fromisoformat(data["start_date"])
        if data.get("end_date"):
            data["end_date"] = datetime.fromisoformat(data["end_date"])

        # Конвертируем результаты
        if data.get("results"):
            results = {}
            for var_name, result_data in data["results"].items():
                result_data["last_updated"] = datetime.fromisoformat(
                    result_data["last_updated"]
                )
                results[var_name] = ExperimentResult(**result_data)
            data["results"] = results

        return ABExperiment(**data)

    def _experiment_to_dict(self, experiment: ABExperiment) -> Dict:
        """Конвертирует эксперимент в словарь"""
        data = asdict(experiment)

        # Конвертируем enum в строки
        data["status"] = experiment.status.value
        data["traffic_split"] = experiment.traffic_split.value

        # Конвертируем даты
        data["start_date"] = experiment.start_date.isoformat()
        if experiment.end_date:
            data["end_date"] = experiment.end_date.isoformat()

        # Конвертируем результаты
        if experiment.results:
            results = {}
            for var_name, result in experiment.results.items():
                result_data = asdict(result)
                result_data["last_updated"] = result.last_updated.isoformat()
                results[var_name] = result_data
            data["results"] = results

        return data

    def create_experiment(
        self,
        name: str,
        description: str,
        variants: List[ModelVariant],
        traffic_split: TrafficSplit = TrafficSplit.EQUAL,
        target_accuracy: float = 0.0,
        min_sample_size: int = 100,
    ) -> str:
        """Создает новый эксперимент"""
        experiment_id = f"exp_{int(time.time() * 1000)}"

        experiment = ABExperiment(
            experiment_id=experiment_id,
            name=name,
            description=description,
            status=ExperimentStatus.DRAFT,
            traffic_split=traffic_split,
            variants=variants,
            start_date=datetime.now(),
            target_accuracy=target_accuracy,
            min_sample_size=min_sample_size,
        )

        self.active_experiments[experiment_id] = experiment
        self._save_experiment(experiment)

        logger.info(f"Created experiment {experiment_id}: {name}")
        return experiment_id

    def start_experiment(self, experiment_id: str) -> bool:
        """Запускает эксперимент"""
        if experiment_id not in self.active_experiments:
            return False

        experiment = self.active_experiments[experiment_id]

        if experiment.status != ExperimentStatus.DRAFT:
            return False

        experiment.status = ExperimentStatus.RUNNING
        experiment.start_date = datetime.now()

        # Инициализируем результаты
        for variant in experiment.variants:
            experiment.results[variant.name] = ExperimentResult(
                variant_name=variant.name,
                total_predictions=0,
                correct_predictions=0,
                accuracy=0.0,
                avg_confidence=0.0,
                processing_time_ms=0.0,
                error_rate=0.0,
                last_updated=datetime.now(),
            )

        self._save_experiment(experiment)
        logger.info(f"Started experiment {experiment_id}")
        return True

    def stop_experiment(self, experiment_id: str) -> bool:
        """Останавливает эксперимент"""
        if experiment_id not in self.active_experiments:
            return False

        experiment = self.active_experiments[experiment_id]
        experiment.status = ExperimentStatus.COMPLETED
        experiment.end_date = datetime.now()

        self._save_experiment(experiment)
        logger.info(f"Stopped experiment {experiment_id}")
        return True

    def get_variant_for_prediction(
        self, experiment_id: str, user_id: int = None
    ) -> Optional[ModelVariant]:
        """Получает вариант модели для предсказания"""
        if experiment_id not in self.active_experiments:
            return None

        experiment = self.active_experiments[experiment_id]

        if experiment.status != ExperimentStatus.RUNNING:
            return None

        # Выбираем вариант на основе трафика
        if experiment.traffic_split == TrafficSplit.EQUAL:
            # Равномерное распределение
            variant = random.choice(experiment.variants)
        elif experiment.traffic_split == TrafficSplit.WEIGHTED:
            # Взвешенное распределение
            weights = [v.weight for v in experiment.variants if v.is_active]
            variants = [v for v in experiment.variants if v.is_active]
            variant = random.choices(variants, weights=weights)[0]
        else:
            # Пользовательское распределение (можно расширить)
            variant = random.choice(experiment.variants)

        return variant

    def record_prediction(
        self,
        experiment_id: str,
        variant_name: str,
        prediction: int,
        probability: float,
        actual_label: int = None,
        processing_time_ms: float = 0.0,
    ):
        """Записывает результат предсказания"""
        if experiment_id not in self.active_experiments:
            return

        experiment = self.active_experiments[experiment_id]

        if variant_name not in experiment.results:
            return

        result = experiment.results[variant_name]

        # Обновляем статистику
        result.total_predictions += 1
        result.avg_confidence = (
            result.avg_confidence * (result.total_predictions - 1) + probability
        ) / result.total_predictions

        # Обновляем время обработки
        if processing_time_ms > 0:
            result.processing_time_ms = (
                result.processing_time_ms * (result.total_predictions - 1)
                + processing_time_ms
            ) / result.total_predictions

        # Если есть фактическая метка, обновляем точность
        if actual_label is not None:
            if prediction == actual_label:
                result.correct_predictions += 1
            result.accuracy = result.correct_predictions / result.total_predictions

        result.last_updated = datetime.now()

        # Сохраняем изменения
        self._save_experiment(experiment)

    def get_experiment_results(
        self, experiment_id: str
    ) -> Optional[Dict[str, ExperimentResult]]:
        """Получает результаты эксперимента"""
        if experiment_id not in self.active_experiments:
            return None

        return self.active_experiments[experiment_id].results

    def get_winning_variant(self, experiment_id: str) -> Optional[str]:
        """Определяет победивший вариант"""
        results = self.get_experiment_results(experiment_id)
        if not results:
            return None

        # Сортируем по точности
        sorted_results = sorted(
            results.items(), key=lambda x: x[1].accuracy, reverse=True
        )

        if len(sorted_results) < 2:
            return None

        # Проверяем статистическую значимость
        best_variant, best_result = sorted_results[0]
        second_variant, second_result = sorted_results[1]

        # Простая проверка значимости (можно улучшить)
        if (
            best_result.total_predictions >= 100
            and best_result.accuracy > second_result.accuracy + 0.05
        ):
            return best_variant

        return None

    def _save_experiment(self, experiment: ABExperiment):
        """Сохраняет эксперимент в файл"""
        exp_file = self.experiments_dir / f"{experiment.experiment_id}.json"

        try:
            with open(exp_file, "w") as f:
                json.dump(self._experiment_to_dict(experiment), f, indent=2)
        except Exception as e:
            logger.error(f"Error saving experiment {experiment.experiment_id}: {e}")

    def list_experiments(self) -> List[Dict[str, Any]]:
        """Список всех экспериментов"""
        experiments = []

        for exp_id, experiment in self.active_experiments.items():
            experiments.append(
                {
                    "experiment_id": exp_id,
                    "name": experiment.name,
                    "status": experiment.status.value,
                    "start_date": experiment.start_date.isoformat(),
                    "end_date": (
                        experiment.end_date.isoformat() if experiment.end_date else None
                    ),
                    "variants_count": len(experiment.variants),
                    "total_predictions": sum(
                        r.total_predictions for r in experiment.results.values()
                    ),
                }
            )

        return experiments


# Глобальный менеджер A/B тестирования
ab_manager = ABTestingManager()


class ABTestingPredictor:
    """Предиктор с поддержкой A/B тестирования"""

    def __init__(self):
        self.ab_manager = ab_manager

    def predict_with_ab_testing(
        self, features: Dict[str, float], experiment_id: str = None, user_id: int = None
    ) -> Tuple[int, float, str]:
        """Предсказывает с A/B тестированием"""
        start_time = time.time()

        # Если нет эксперимента, используем базовую модель
        if not experiment_id or experiment_id not in self.ab_manager.active_experiments:
            from src.ml.ml_model import predict_from_features_dict

            prediction, probability = predict_from_features_dict(features)
            return prediction, probability, "default"

        # Получаем вариант для тестирования
        variant = self.ab_manager.get_variant_for_prediction(experiment_id, user_id)
        if not variant:
            # Fallback к базовой модели
            from src.ml.ml_model import predict_from_features_dict

            prediction, probability = predict_from_features_dict(features)
            return prediction, probability, "default"

        # Предсказываем с выбранной моделью
        try:
            if variant.model_type == "basic":
                from src.ml.ml_model import predict_from_features_dict

                prediction, probability = predict_from_features_dict(features)
            elif variant.model_type == "enhanced":
                from src.ml.enhanced_ml_model import predict_enhanced

                prediction, probability = predict_enhanced(features)
            elif variant.model_type == "multitask":
                from src.ml.multitask_model import predict_multitask

                result = predict_multitask(features)
                if result:
                    prediction = (
                        1 if result.get("authenticity_prediction", False) else 0
                    )
                    probability = result.get("authenticity_confidence", 0.5)
                else:
                    prediction, probability = 0, 0.0
            else:
                # Fallback
                from src.ml.ml_model import predict_from_features_dict

                prediction, probability = predict_from_features_dict(features)

            processing_time = (time.time() - start_time) * 1000

            # Записываем результат
            self.ab_manager.record_prediction(
                experiment_id,
                variant.name,
                prediction,
                probability,
                processing_time_ms=processing_time,
            )

            return prediction, probability, variant.name

        except Exception as e:
            logger.error(f"Error in A/B testing prediction: {e}")
            # Fallback к базовой модели
            from src.ml.ml_model import predict_from_features_dict

            prediction, probability = predict_from_features_dict(features)
            return prediction, probability, "error_fallback"


# Глобальный предиктор с A/B тестированием
ab_predictor = ABTestingPredictor()


def create_model_comparison_experiment() -> str:
    """Создает эксперимент для сравнения моделей"""
    variants = [
        ModelVariant(
            name="basic_model",
            model_type="basic",
            weight=0.33,
            config={"description": "Базовая модель"},
        ),
        ModelVariant(
            name="enhanced_model",
            model_type="enhanced",
            weight=0.33,
            config={"description": "Улучшенная модель с дополнительными признаками"},
        ),
        ModelVariant(
            name="multitask_model",
            model_type="multitask",
            weight=0.34,
            config={"description": "Многозадачная модель"},
        ),
    ]

    experiment_id = ab_manager.create_experiment(
        name="Model Comparison",
        description="Сравнение базовой, улучшенной и многозадачной моделей",
        variants=variants,
        traffic_split=TrafficSplit.WEIGHTED,
        target_accuracy=0.85,
        min_sample_size=200,
    )

    return experiment_id


def start_model_comparison() -> str:
    """Запускает сравнение моделей"""
    experiment_id = create_model_comparison_experiment()
    ab_manager.start_experiment(experiment_id)
    return experiment_id


def get_experiment_status(experiment_id: str) -> Dict[str, Any]:
    """Получает статус эксперимента"""
    if experiment_id not in ab_manager.active_experiments:
        return {"error": "Experiment not found"}

    experiment = ab_manager.active_experiments[experiment_id]
    results = ab_manager.get_experiment_results(experiment_id)

    return {
        "experiment_id": experiment_id,
        "name": experiment.name,
        "status": experiment.status.value,
        "start_date": experiment.start_date.isoformat(),
        "end_date": experiment.end_date.isoformat() if experiment.end_date else None,
        "variants": [
            {
                "name": var.name,
                "model_type": var.model_type,
                "weight": var.weight,
                "is_active": var.is_active,
            }
            for var in experiment.variants
        ],
        "results": {
            name: {
                "total_predictions": result.total_predictions,
                "accuracy": result.accuracy,
                "avg_confidence": result.avg_confidence,
                "processing_time_ms": result.processing_time_ms,
                "error_rate": result.error_rate,
            }
            for name, result in results.items()
        },
        "winning_variant": ab_manager.get_winning_variant(experiment_id),
    }
