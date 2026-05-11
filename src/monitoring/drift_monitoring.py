#!/usr/bin/env python3
"""
Система мониторинга дрифта данных и моделей.
"""

import os
import json
import numpy as np
import pandas as pd
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional, Tuple
from pathlib import Path
import logging
from scipy import stats
# from sklearn.metrics import kl_divergence  # Не используется в коде
from sklearn.preprocessing import StandardScaler

# Настройка логирования
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class DriftDetector:
    """Детектор дрифта данных и моделей"""
    
    def __init__(self, config: Dict[str, Any] = None):
        self.config = config or self._default_config()
        self.reference_data = None
        self.drift_history = []
        
        # Создаем директории
        self.drift_dir = Path("drift_monitoring")
        self.drift_dir.mkdir(exist_ok=True)
        
        self.history_file = self.drift_dir / "drift_history.json"
        self.load_history()
    
    def _default_config(self) -> Dict[str, Any]:
        """Конфигурация по умолчанию"""
        return {
            "drift_thresholds": {
                "statistical_drift": 0.1,
                "prediction_drift": 0.15,
                "data_drift": 0.2,
                "concept_drift": 0.25
            },
            "detection_methods": {
                "ks_test": True,
                "psi": True,
                "kl_divergence": True,
                "wasserstein_distance": True
            },
            "window_settings": {
                "reference_window_days": 30,
                "detection_window_days": 7,
                "min_samples": 100
            },
            "alert_settings": {
                "enable_alerts": True,
                "alert_cooldown_hours": 24
            }
        }
    
    def load_history(self):
        """Загрузка истории дрифта"""
        if self.history_file.exists():
            with open(self.history_file, 'r', encoding='utf-8') as f:
                self.drift_history = json.load(f)
        else:
            self.drift_history = []
    
    def save_history(self):
        """Сохранение истории дрифта"""
        with open(self.history_file, 'w', encoding='utf-8') as f:
            json.dump(self.drift_history, f, indent=2, ensure_ascii=False)
    
    def set_reference_data(self, data: pd.DataFrame, timestamp: str = None):
        """Установка референсных данных"""
        self.reference_data = {
            "data": data,
            "timestamp": timestamp or datetime.now().isoformat(),
            "features": list(data.columns),
            "shape": data.shape
        }
        
        logger.info(f"Reference data set: {data.shape} samples, {len(data.columns)} features")
    
    def detect_data_drift(self, current_data: pd.DataFrame, 
                         feature_names: List[str] = None) -> Dict[str, Any]:
        """Детекция дрифта данных"""
        if self.reference_data is None:
            return {"error": "No reference data available"}
        
        if current_data.empty:
            return {"error": "Current data is empty"}
        
        # Выбираем признаки для анализа
        if feature_names is None:
            feature_names = [col for col in current_data.columns 
                           if col in self.reference_data["features"]]
        
        drift_results = {}
        overall_drift_detected = False
        
        for feature in feature_names:
            if feature not in current_data.columns:
                continue
            
            # Получаем данные для признака
            ref_data = self.reference_data["data"][feature].dropna()
            curr_data = current_data[feature].dropna()
            
            if len(ref_data) < 10 or len(curr_data) < 10:
                continue
            
            # Вычисляем метрики дрифта
            drift_metrics = self._calculate_drift_metrics(ref_data, curr_data)
            drift_results[feature] = drift_metrics
            
            # Проверяем на дрифт
            if drift_metrics["drift_detected"]:
                overall_drift_detected = True
        
        # Общий результат
        result = {
            "timestamp": datetime.now().isoformat(),
            "drift_detected": overall_drift_detected,
            "feature_results": drift_results,
            "reference_timestamp": self.reference_data["timestamp"],
            "current_samples": len(current_data),
            "reference_samples": len(self.reference_data["data"])
        }
        
        # Сохраняем результат
        self.drift_history.append(result)
        self.save_history()
        
        return result
    
    def _calculate_drift_metrics(self, ref_data: pd.Series, curr_data: pd.Series) -> Dict[str, Any]:
        """Вычисление метрик дрифта для одного признака"""
        metrics = {}
        
        # 1. Kolmogorov-Smirnov тест
        if self.config["detection_methods"]["ks_test"]:
            try:
                ks_stat, ks_pvalue = stats.ks_2samp(ref_data, curr_data)
                metrics["ks_statistic"] = ks_stat
                metrics["ks_pvalue"] = ks_pvalue
                metrics["ks_drift"] = ks_pvalue < 0.05
            except Exception as e:
                logger.warning(f"KS test failed: {e}")
                metrics["ks_drift"] = False
        
        # 2. Population Stability Index (PSI)
        if self.config["detection_methods"]["psi"]:
            try:
                psi_score = self._calculate_psi(ref_data, curr_data)
                metrics["psi_score"] = psi_score
                metrics["psi_drift"] = psi_score > self.config["drift_thresholds"]["data_drift"]
            except Exception as e:
                logger.warning(f"PSI calculation failed: {e}")
                metrics["psi_drift"] = False
        
        # 3. KL Divergence
        if self.config["detection_methods"]["kl_divergence"]:
            try:
                kl_score = self._calculate_kl_divergence(ref_data, curr_data)
                metrics["kl_divergence"] = kl_score
                metrics["kl_drift"] = kl_score > self.config["drift_thresholds"]["statistical_drift"]
            except Exception as e:
                logger.warning(f"KL divergence calculation failed: {e}")
                metrics["kl_drift"] = False
        
        # 4. Wasserstein Distance
        if self.config["detection_methods"]["wasserstein_distance"]:
            try:
                wasserstein_dist = self._calculate_wasserstein_distance(ref_data, curr_data)
                metrics["wasserstein_distance"] = wasserstein_dist
                metrics["wasserstein_drift"] = wasserstein_dist > self.config["drift_thresholds"]["statistical_drift"]
            except Exception as e:
                logger.warning(f"Wasserstein distance calculation failed: {e}")
                metrics["wasserstein_drift"] = False
        
        # Общее решение о дрифте
        drift_detected = any([
            metrics.get("ks_drift", False),
            metrics.get("psi_drift", False),
            metrics.get("kl_drift", False),
            metrics.get("wasserstein_drift", False)
        ])
        
        metrics["drift_detected"] = drift_detected
        
        return metrics
    
    def _calculate_psi(self, ref_data: pd.Series, curr_data: pd.Series, bins: int = 10) -> float:
        """Вычисление Population Stability Index"""
        # Создаем бинны на основе референсных данных
        ref_min, ref_max = ref_data.min(), ref_data.max()
        bin_edges = np.linspace(ref_min, ref_max, bins + 1)
        
        # Вычисляем частоты
        ref_counts, _ = np.histogram(ref_data, bins=bin_edges)
        curr_counts, _ = np.histogram(curr_data, bins=bin_edges)
        
        # Нормализуем до вероятностей
        ref_probs = ref_counts / len(ref_data)
        curr_probs = curr_counts / len(curr_data)
        
        # Избегаем деления на ноль
        ref_probs = np.where(ref_probs == 0, 1e-6, ref_probs)
        curr_probs = np.where(curr_probs == 0, 1e-6, curr_probs)
        
        # Вычисляем PSI
        psi = np.sum((curr_probs - ref_probs) * np.log(curr_probs / ref_probs))
        
        return psi
    
    def _calculate_kl_divergence(self, ref_data: pd.Series, curr_data: pd.Series, bins: int = 20) -> float:
        """Вычисление KL дивергенции"""
        # Создаем бинны
        ref_min, ref_max = ref_data.min(), ref_data.max()
        bin_edges = np.linspace(ref_min, ref_max, bins + 1)
        
        # Вычисляем гистограммы
        ref_counts, _ = np.histogram(ref_data, bins=bin_edges)
        curr_counts, _ = np.histogram(curr_data, bins=bin_edges)
        
        # Нормализуем
        ref_probs = ref_counts / len(ref_data)
        curr_probs = curr_counts / len(curr_data)
        
        # Избегаем нулевых вероятностей
        ref_probs = np.where(ref_probs == 0, 1e-10, ref_probs)
        curr_probs = np.where(curr_probs == 0, 1e-10, curr_probs)
        
        # Вычисляем KL дивергенцию
        kl_div = np.sum(ref_probs * np.log(ref_probs / curr_probs))
        
        return kl_div
    
    def _calculate_wasserstein_distance(self, ref_data: pd.Series, curr_data: pd.Series) -> float:
        """Вычисление Wasserstein расстояния"""
        from scipy.stats import wasserstein_distance
        return wasserstein_distance(ref_data, curr_data)
    
    def detect_prediction_drift(self, reference_predictions: List[Any], 
                               current_predictions: List[Any]) -> Dict[str, Any]:
        """Детекция дрифта предсказаний"""
        if not reference_predictions or not current_predictions:
            return {"error": "Insufficient prediction data"}
        
        # Конвертируем в numpy arrays
        ref_preds = np.array(reference_predictions)
        curr_preds = np.array(current_predictions)
        
        # Вычисляем метрики дрифта предсказаний
        drift_metrics = self._calculate_drift_metrics(
            pd.Series(ref_preds), 
            pd.Series(curr_preds)
        )
        
        result = {
            "timestamp": datetime.now().isoformat(),
            "drift_detected": drift_metrics["drift_detected"],
            "metrics": drift_metrics,
            "reference_predictions_count": len(reference_predictions),
            "current_predictions_count": len(current_predictions)
        }
        
        return result
    
    def detect_concept_drift(self, reference_data: pd.DataFrame, 
                           current_data: pd.DataFrame,
                           target_column: str) -> Dict[str, Any]:
        """Детекция концептуального дрифта"""
        if target_column not in reference_data.columns or target_column not in current_data.columns:
            return {"error": f"Target column '{target_column}' not found"}
        
        # Разделяем на признаки и целевую переменную
        ref_features = reference_data.drop(columns=[target_column])
        ref_targets = reference_data[target_column]
        
        curr_features = current_data.drop(columns=[target_column])
        curr_targets = current_data[target_column]
        
        # Проверяем дрифт в признаках
        feature_drift = self.detect_data_drift(curr_features, list(ref_features.columns))
        
        # Проверяем дрифт в целевой переменной
        target_drift = self._calculate_drift_metrics(ref_targets, curr_targets)
        
        # Концептуальный дрифт происходит, когда признаки не изменились,
        # но изменилась связь между признаками и целевой переменной
        concept_drift_detected = (
            not feature_drift.get("drift_detected", True) and 
            target_drift.get("drift_detected", False)
        )
        
        result = {
            "timestamp": datetime.now().isoformat(),
            "concept_drift_detected": concept_drift_detected,
            "feature_drift": feature_drift,
            "target_drift": target_drift,
            "reference_samples": len(reference_data),
            "current_samples": len(current_data)
        }
        
        return result
    
    def get_drift_summary(self, days: int = 30) -> Dict[str, Any]:
        """Получение сводки по дрифту"""
        cutoff_date = datetime.now() - timedelta(days=days)
        
        recent_drift = [
            d for d in self.drift_history
            if datetime.fromisoformat(d["timestamp"]) > cutoff_date
        ]
        
        if not recent_drift:
            return {"message": "No drift data available for the specified period"}
        
        # Анализируем результаты
        total_checks = len(recent_drift)
        drift_detected_count = sum(1 for d in recent_drift if d.get("drift_detected", False))
        
        # Анализ по признакам
        feature_drift_stats = {}
        for drift_result in recent_drift:
            for feature, metrics in drift_result.get("feature_results", {}).items():
                if feature not in feature_drift_stats:
                    feature_drift_stats[feature] = {"checks": 0, "drifts": 0}
                
                feature_drift_stats[feature]["checks"] += 1
                if metrics.get("drift_detected", False):
                    feature_drift_stats[feature]["drifts"] += 1
        
        # Вычисляем проценты дрифта для каждого признака
        for feature in feature_drift_stats:
            stats = feature_drift_stats[feature]
            stats["drift_percentage"] = (stats["drifts"] / stats["checks"]) * 100 if stats["checks"] > 0 else 0
        
        return {
            "period_days": days,
            "total_checks": total_checks,
            "drift_detected_count": drift_detected_count,
            "drift_percentage": (drift_detected_count / total_checks) * 100 if total_checks > 0 else 0,
            "feature_drift_stats": feature_drift_stats,
            "last_check": recent_drift[-1]["timestamp"] if recent_drift else None
        }
    
    def generate_drift_report(self) -> Dict[str, Any]:
        """Генерация отчета по дрифту"""
        summary = self.get_drift_summary()
        
        return {
            "timestamp": datetime.now().isoformat(),
            "summary": summary,
            "config": self.config,
            "reference_data_available": self.reference_data is not None,
            "total_history_records": len(self.drift_history)
        }

# Глобальный детектор дрифта
drift_detector = DriftDetector()

def set_reference_data(data: pd.DataFrame, timestamp: str = None):
    """Установка референсных данных"""
    drift_detector.set_reference_data(data, timestamp)

def detect_data_drift(current_data: pd.DataFrame, feature_names: List[str] = None) -> Dict[str, Any]:
    """Детекция дрифта данных"""
    return drift_detector.detect_data_drift(current_data, feature_names)

def detect_prediction_drift(reference_predictions: List[Any], current_predictions: List[Any]) -> Dict[str, Any]:
    """Детекция дрифта предсказаний"""
    return drift_detector.detect_prediction_drift(reference_predictions, current_predictions)

def get_drift_summary(days: int = 30) -> Dict[str, Any]:
    """Получение сводки по дрифту"""
    return drift_detector.get_drift_summary(days)
