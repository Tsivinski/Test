#!/usr/bin/env python3
"""
Система мониторинга ML моделей.
"""

import os
import json
import time
import hashlib
import numpy as np
import pandas as pd
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional
from pathlib import Path
import logging

# Настройка логирования
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class ModelMonitor:
    """Мониторинг ML моделей"""
    
    def __init__(self, model_path: str, monitoring_config: Dict[str, Any] = None):
        self.model_path = model_path
        self.config = monitoring_config or self._default_config()
        self.metrics_history = []
        self.alerts = []
        
        # Создаем директории для мониторинга
        self.monitoring_dir = Path("monitoring_data")
        self.monitoring_dir.mkdir(exist_ok=True)
        
        self.metrics_file = self.monitoring_dir / "metrics.json"
        self.alerts_file = self.monitoring_dir / "alerts.json"
        
    def _default_config(self) -> Dict[str, Any]:
        """Конфигурация по умолчанию"""
        return {
            "performance_thresholds": {
                "latency_ms": 1000,
                "throughput_per_sec": 10,
                "accuracy": 0.8,
                "memory_usage_mb": 1000
            },
            "drift_thresholds": {
                "statistical_drift": 0.1,
                "prediction_drift": 0.15,
                "data_drift": 0.2
            },
            "alert_settings": {
                "email_alerts": False,
                "slack_webhook": None,
                "alert_cooldown_minutes": 30
            }
        }
    
    def log_prediction(self, input_data: Dict[str, Any], prediction: Any, 
                      confidence: float = None, latency_ms: float = None):
        """Логирование предсказания модели"""
        timestamp = datetime.now().isoformat()
        
        # Создаем хеш входных данных для отслеживания
        input_hash = self._create_input_hash(input_data)
        
        prediction_log = {
            "timestamp": timestamp,
            "input_hash": input_hash,
            "prediction": prediction,
            "confidence": confidence,
            "latency_ms": latency_ms,
            "model_path": self.model_path
        }
        
        # Сохраняем в файл
        self._append_to_json_file(self.monitoring_dir / "predictions.json", prediction_log)
        
        # Обновляем метрики
        self._update_metrics(prediction_log)
        
        # Проверяем на аномалии
        self._check_for_anomalies(prediction_log)
    
    def _create_input_hash(self, input_data: Dict[str, Any]) -> str:
        """Создание хеша входных данных"""
        # Сортируем ключи для консистентности
        sorted_data = json.dumps(input_data, sort_keys=True)
        return hashlib.md5(sorted_data.encode()).hexdigest()
    
    def _append_to_json_file(self, file_path: Path, data: Dict[str, Any]):
        """Добавление данных в JSON файл"""
        if file_path.exists():
            with open(file_path, 'r', encoding='utf-8') as f:
                existing_data = json.load(f)
        else:
            existing_data = []
        
        existing_data.append(data)
        
        with open(file_path, 'w', encoding='utf-8') as f:
            json.dump(existing_data, f, indent=2, ensure_ascii=False)
    
    def _update_metrics(self, prediction_log: Dict[str, Any]):
        """Обновление метрик"""
        current_metrics = {
            "timestamp": prediction_log["timestamp"],
            "latency_ms": prediction_log.get("latency_ms", 0),
            "confidence": prediction_log.get("confidence", 0),
            "throughput_per_sec": 1.0  # Базовое значение
        }
        
        self.metrics_history.append(current_metrics)
        
        # Сохраняем метрики
        with open(self.metrics_file, 'w', encoding='utf-8') as f:
            json.dump(self.metrics_history, f, indent=2, ensure_ascii=False)
    
    def _check_for_anomalies(self, prediction_log: Dict[str, Any]):
        """Проверка на аномалии"""
        alerts = []
        
        # Проверка производительности
        if prediction_log.get("latency_ms", 0) > self.config["performance_thresholds"]["latency_ms"]:
            alerts.append({
                "type": "performance",
                "message": f"High latency: {prediction_log.get('latency_ms', 0)}ms",
                "timestamp": prediction_log["timestamp"],
                "severity": "warning"
            })
        
        # Проверка уверенности
        if prediction_log.get("confidence", 1.0) < self.config["performance_thresholds"]["accuracy"]:
            alerts.append({
                "type": "confidence",
                "message": f"Low confidence: {prediction_log.get('confidence', 0)}",
                "timestamp": prediction_log["timestamp"],
                "severity": "warning"
            })
        
        # Сохраняем алерты
        if alerts:
            self.alerts.extend(alerts)
            with open(self.alerts_file, 'w', encoding='utf-8') as f:
                json.dump(self.alerts, f, indent=2, ensure_ascii=False)
    
    def get_performance_metrics(self, hours: int = 24) -> Dict[str, Any]:
        """Получение метрик производительности"""
        cutoff_time = datetime.now() - timedelta(hours=hours)
        
        recent_metrics = [
            m for m in self.metrics_history 
            if datetime.fromisoformat(m["timestamp"]) > cutoff_time
        ]
        
        if not recent_metrics:
            return {"error": "No recent metrics available"}
        
        latencies = [m["latency_ms"] for m in recent_metrics if m["latency_ms"]]
        confidences = [m["confidence"] for m in recent_metrics if m["confidence"]]
        
        return {
            "total_predictions": len(recent_metrics),
            "avg_latency_ms": np.mean(latencies) if latencies else 0,
            "max_latency_ms": np.max(latencies) if latencies else 0,
            "avg_confidence": np.mean(confidences) if confidences else 0,
            "min_confidence": np.min(confidences) if confidences else 0,
            "time_range": {
                "start": recent_metrics[0]["timestamp"],
                "end": recent_metrics[-1]["timestamp"]
            }
        }
    
    def detect_data_drift(self, reference_data: List[Dict], current_data: List[Dict]) -> Dict[str, Any]:
        """Детекция дрифта данных"""
        if not reference_data or not current_data:
            return {"error": "Insufficient data for drift detection"}
        
        # Простая статистическая проверка
        ref_features = self._extract_features(reference_data)
        curr_features = self._extract_features(current_data)
        
        drift_scores = {}
        
        for feature in ref_features.columns:
            if feature in curr_features.columns:
                # Сравниваем распределения
                ref_mean = ref_features[feature].mean()
                curr_mean = curr_features[feature].mean()
                
                ref_std = ref_features[feature].std()
                curr_std = curr_features[feature].std()
                
                # Простая метрика дрифта
                drift_score = abs(ref_mean - curr_mean) / (ref_std + 1e-8)
                drift_scores[feature] = drift_score
        
        avg_drift = np.mean(list(drift_scores.values())) if drift_scores else 0
        
        return {
            "drift_detected": avg_drift > self.config["drift_thresholds"]["data_drift"],
            "drift_score": avg_drift,
            "feature_drifts": drift_scores,
            "threshold": self.config["drift_thresholds"]["data_drift"]
        }
    
    def _extract_features(self, data: List[Dict]) -> pd.DataFrame:
        """Извлечение признаков из данных"""
        features = []
        for item in data:
            feature_dict = {}
            for key, value in item.items():
                if isinstance(value, (int, float)):
                    feature_dict[key] = value
                elif isinstance(value, str):
                    # Простое кодирование строк
                    feature_dict[f"{key}_len"] = len(value)
            features.append(feature_dict)
        
        return pd.DataFrame(features)
    
    def get_model_health(self) -> Dict[str, Any]:
        """Получение здоровья модели"""
        recent_metrics = self.get_performance_metrics(hours=1)
        
        if "error" in recent_metrics:
            return {"status": "unknown", "message": recent_metrics["error"]}
        
        # Оценка здоровья
        health_score = 100
        
        # Штрафы за плохую производительность
        if recent_metrics["avg_latency_ms"] > self.config["performance_thresholds"]["latency_ms"]:
            health_score -= 20
        
        if recent_metrics["avg_confidence"] < self.config["performance_thresholds"]["accuracy"]:
            health_score -= 30
        
        # Определяем статус
        if health_score >= 80:
            status = "healthy"
        elif health_score >= 60:
            status = "warning"
        else:
            status = "critical"
        
        return {
            "status": status,
            "health_score": health_score,
            "metrics": recent_metrics,
            "alerts_count": len(self.alerts),
            "last_check": datetime.now().isoformat()
        }
    
    def generate_report(self) -> Dict[str, Any]:
        """Генерация отчета о мониторинге"""
        health = self.get_model_health()
        performance = self.get_performance_metrics(hours=24)
        
        return {
            "model_path": self.model_path,
            "timestamp": datetime.now().isoformat(),
            "health": health,
            "performance": performance,
            "config": self.config,
            "total_predictions": len(self.metrics_history),
            "total_alerts": len(self.alerts)
        }

class ModelMonitoringSystem:
    """Система мониторинга для множества моделей"""
    
    def __init__(self):
        self.monitors = {}
        self.system_config = {
            "check_interval_minutes": 5,
            "retention_days": 30,
            "alert_channels": []
        }
    
    def add_model(self, model_path: str, config: Dict[str, Any] = None):
        """Добавление модели для мониторинга"""
        self.monitors[model_path] = ModelMonitor(model_path, config)
        logger.info(f"Added model for monitoring: {model_path}")
    
    def log_prediction(self, model_path: str, input_data: Dict, prediction: Any, 
                      confidence: float = None, latency_ms: float = None):
        """Логирование предсказания для конкретной модели"""
        if model_path in self.monitors:
            self.monitors[model_path].log_prediction(
                input_data, prediction, confidence, latency_ms
            )
        else:
            logger.warning(f"Model {model_path} not found in monitoring system")
    
    def get_system_health(self) -> Dict[str, Any]:
        """Получение здоровья всей системы"""
        model_healths = {}
        overall_status = "healthy"
        
        for model_path, monitor in self.monitors.items():
            health = monitor.get_model_health()
            model_healths[model_path] = health
            
            if health["status"] == "critical":
                overall_status = "critical"
            elif health["status"] == "warning" and overall_status == "healthy":
                overall_status = "warning"
        
        return {
            "overall_status": overall_status,
            "models": model_healths,
            "total_models": len(self.monitors),
            "timestamp": datetime.now().isoformat()
        }
    
    def cleanup_old_data(self):
        """Очистка старых данных"""
        cutoff_date = datetime.now() - timedelta(days=self.system_config["retention_days"])
        
        for monitor in self.monitors.values():
            # Очистка старых метрик
            recent_metrics = [
                m for m in monitor.metrics_history
                if datetime.fromisoformat(m["timestamp"]) > cutoff_date
            ]
            monitor.metrics_history = recent_metrics
            
            # Сохранение обновленных данных
            with open(monitor.metrics_file, 'w', encoding='utf-8') as f:
                json.dump(recent_metrics, f, indent=2, ensure_ascii=False)
        
        logger.info("Cleaned up old monitoring data")

# Глобальная система мониторинга
monitoring_system = ModelMonitoringSystem()

def get_model_monitor(model_path: str) -> ModelMonitor:
    """Получение монитора для модели"""
    if model_path not in monitoring_system.monitors:
        monitoring_system.add_model(model_path)
    return monitoring_system.monitors[model_path]

def log_model_prediction(model_path: str, input_data: Dict, prediction: Any, 
                        confidence: float = None, latency_ms: float = None):
    """Логирование предсказания модели"""
    monitoring_system.log_prediction(model_path, input_data, prediction, confidence, latency_ms)

def get_system_health() -> Dict[str, Any]:
    """Получение здоровья системы"""
    return monitoring_system.get_system_health()
