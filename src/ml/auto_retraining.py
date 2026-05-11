#!/usr/bin/env python3
"""
Система автоматического переобучения ML моделей.
"""

import os
import json
import time
import schedule
import threading
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional
from pathlib import Path
import logging

# Настройка логирования
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class AutoRetrainingSystem:
    """Система автоматического переобучения"""
    
    def __init__(self, config: Dict[str, Any] = None):
        self.config = config or self._default_config()
        self.retraining_history = []
        self.is_running = False
        self.thread = None
        
        # Создаем директории
        self.retraining_dir = Path("retraining_data")
        self.retraining_dir.mkdir(exist_ok=True)
        
        self.history_file = self.retraining_dir / "retraining_history.json"
        self.load_history()
    
    def _default_config(self) -> Dict[str, Any]:
        """Конфигурация по умолчанию"""
        return {
            "retraining_triggers": {
                "performance_degradation": {
                    "enabled": True,
                    "accuracy_threshold": 0.8,
                    "latency_threshold_ms": 1000
                },
                "data_drift": {
                    "enabled": True,
                    "drift_threshold": 0.2
                },
                "scheduled": {
                    "enabled": True,
                    "interval_hours": 24
                },
                "new_data_threshold": {
                    "enabled": True,
                    "min_new_samples": 100
                }
            },
            "retraining_settings": {
                "max_retraining_attempts": 3,
                "retraining_timeout_minutes": 30,
                "backup_models": True,
                "validation_split": 0.2
            },
            "model_deployment": {
                "auto_deploy": True,
                "deployment_threshold": 0.85,
                "rollback_on_failure": True
            }
        }
    
    def load_history(self):
        """Загрузка истории переобучения"""
        if self.history_file.exists():
            with open(self.history_file, 'r', encoding='utf-8') as f:
                self.retraining_history = json.load(f)
        else:
            self.retraining_history = []
    
    def save_history(self):
        """Сохранение истории переобучения"""
        with open(self.history_file, 'w', encoding='utf-8') as f:
            json.dump(self.retraining_history, f, indent=2, ensure_ascii=False)
    
    def start_monitoring(self):
        """Запуск мониторинга для автоматического переобучения"""
        if self.is_running:
            logger.warning("Auto-retraining monitoring is already running")
            return
        
        self.is_running = True
        
        # Настраиваем расписание
        if self.config["retraining_triggers"]["scheduled"]["enabled"]:
            interval = self.config["retraining_triggers"]["scheduled"]["interval_hours"]
            schedule.every(interval).hours.do(self._scheduled_retraining_check)
        
        # Запускаем в отдельном потоке
        self.thread = threading.Thread(target=self._monitoring_loop, daemon=True)
        self.thread.start()
        
        logger.info("Auto-retraining monitoring started")
    
    def stop_monitoring(self):
        """Остановка мониторинга"""
        self.is_running = False
        if self.thread:
            self.thread.join(timeout=5)
        logger.info("Auto-retraining monitoring stopped")
    
    def _monitoring_loop(self):
        """Основной цикл мониторинга"""
        while self.is_running:
            try:
                # Проверяем триггеры переобучения
                self._check_retraining_triggers()
                
                # Ждем перед следующей проверкой
                time.sleep(60)  # Проверяем каждую минуту
                
            except Exception as e:
                logger.error(f"Error in monitoring loop: {e}")
                time.sleep(60)
    
    def _check_retraining_triggers(self):
        """Проверка триггеров переобучения"""
        triggers = self.config["retraining_triggers"]
        
        # Проверка деградации производительности
        if triggers["performance_degradation"]["enabled"]:
            if self._check_performance_degradation():
                self._trigger_retraining("performance_degradation")
        
        # Проверка дрифта данных
        if triggers["data_drift"]["enabled"]:
            if self._check_data_drift():
                self._trigger_retraining("data_drift")
        
        # Проверка новых данных
        if triggers["new_data_threshold"]["enabled"]:
            if self._check_new_data_threshold():
                self._trigger_retraining("new_data_threshold")
    
    def _check_performance_degradation(self) -> bool:
        """Проверка деградации производительности"""
        try:
            from src.monitoring.model_monitoring import monitoring_system
            
            system_health = monitoring_system.get_system_health()
            
            for model_path, health in system_health["models"].items():
                if health["status"] == "critical":
                    logger.warning(f"Performance degradation detected for {model_path}")
                    return True
                    
                # Проверяем метрики
                metrics = health.get("metrics", {})
                if metrics.get("avg_confidence", 1.0) < self.config["retraining_triggers"]["performance_degradation"]["accuracy_threshold"]:
                    logger.warning(f"Low accuracy detected for {model_path}")
                    return True
                
                if metrics.get("avg_latency_ms", 0) > self.config["retraining_triggers"]["performance_degradation"]["latency_threshold_ms"]:
                    logger.warning(f"High latency detected for {model_path}")
                    return True
            
            return False
            
        except Exception as e:
            logger.error(f"Error checking performance degradation: {e}")
            return False
    
    def _check_data_drift(self) -> bool:
        """Проверка дрифта данных"""
        try:
            # Здесь должна быть логика проверки дрифта данных
            # Для демонстрации возвращаем False
            return False
            
        except Exception as e:
            logger.error(f"Error checking data drift: {e}")
            return False
    
    def _check_new_data_threshold(self) -> bool:
        """Проверка порога новых данных"""
        try:
            # Проверяем количество новых данных в базе
            import sqlite3
            conn = sqlite3.connect("checks.db")
            cur = conn.cursor()
            
            # Получаем количество новых записей за последние 24 часа
            cur.execute("""
                SELECT COUNT(*) FROM checks 
                WHERE created_at > datetime('now', '-24 hours')
            """)
            
            new_records = cur.fetchone()[0]
            conn.close()
            
            threshold = self.config["retraining_triggers"]["new_data_threshold"]["min_new_samples"]
            
            if new_records >= threshold:
                logger.info(f"New data threshold reached: {new_records} >= {threshold}")
                return True
            
            return False
            
        except Exception as e:
            logger.error(f"Error checking new data threshold: {e}")
            return False
    
    def _scheduled_retraining_check(self):
        """Проверка по расписанию"""
        logger.info("Scheduled retraining check triggered")
        self._trigger_retraining("scheduled")
    
    def _trigger_retraining(self, trigger_type: str):
        """Запуск переобучения"""
        logger.info(f"Retraining triggered by: {trigger_type}")
        
        retraining_record = {
            "timestamp": datetime.now().isoformat(),
            "trigger": trigger_type,
            "status": "started",
            "attempts": 0
        }
        
        self.retraining_history.append(retraining_record)
        self.save_history()
        
        # Запускаем переобучение в отдельном потоке
        retraining_thread = threading.Thread(
            target=self._execute_retraining,
            args=(retraining_record,),
            daemon=True
        )
        retraining_thread.start()
    
    def _execute_retraining(self, retraining_record: Dict[str, Any]):
        """Выполнение переобучения"""
        try:
            retraining_record["attempts"] += 1
            retraining_record["status"] = "running"
            self.save_history()
            
            logger.info("Starting model retraining...")
            
            # Здесь должна быть логика переобучения
            # Для демонстрации используем простую логику
            
            # 1. Подготовка данных
            self._prepare_training_data()
            
            # 2. Обучение модели
            model_performance = self._train_model()
            
            # 3. Валидация модели
            if model_performance["accuracy"] >= self.config["model_deployment"]["deployment_threshold"]:
                # 4. Деплой модели
                self._deploy_model(model_performance)
                
                retraining_record["status"] = "completed"
                retraining_record["performance"] = model_performance
                logger.info("Model retraining completed successfully")
            else:
                retraining_record["status"] = "failed"
                retraining_record["error"] = "Model performance below threshold"
                logger.warning("Model retraining failed: performance below threshold")
            
        except Exception as e:
            retraining_record["status"] = "failed"
            retraining_record["error"] = str(e)
            logger.error(f"Model retraining failed: {e}")
        
        finally:
            retraining_record["completed_at"] = datetime.now().isoformat()
            self.save_history()
    
    def _prepare_training_data(self):
        """Подготовка данных для обучения"""
        logger.info("Preparing training data...")
        # Здесь должна быть логика подготовки данных
        time.sleep(1)  # Имитация работы
    
    def _train_model(self) -> Dict[str, Any]:
        """Обучение модели"""
        logger.info("Training model...")
        # Здесь должна быть логика обучения модели
        time.sleep(2)  # Имитация обучения
        
        # Возвращаем примерные метрики
        return {
            "accuracy": 0.92,
            "f1_score": 0.89,
            "precision": 0.91,
            "recall": 0.87,
            "training_time_seconds": 120
        }
    
    def _deploy_model(self, performance: Dict[str, Any]):
        """Деплой модели"""
        logger.info("Deploying model...")
        
        # Создаем бэкап старой модели
        if self.config["retraining_settings"]["backup_models"]:
            self._backup_current_model()
        
        # Деплоим новую модель
        model_path = f"models/retrained_model_{int(time.time())}.pt"
        
        # Здесь должна быть логика сохранения и деплоя модели
        logger.info(f"Model deployed to: {model_path}")
        
        # Обновляем конфигурацию
        self._update_model_config(model_path, performance)
    
    def _backup_current_model(self):
        """Создание бэкапа текущей модели"""
        backup_dir = Path("model_backups")
        backup_dir.mkdir(exist_ok=True)
        
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_path = backup_dir / f"model_backup_{timestamp}.pt"
        
        # Здесь должна быть логика копирования модели
        logger.info(f"Model backup created: {backup_path}")
    
    def _update_model_config(self, model_path: str, performance: Dict[str, Any]):
        """Обновление конфигурации модели"""
        config_update = {
            "model_path": model_path,
            "performance": performance,
            "deployed_at": datetime.now().isoformat()
        }
        
        config_file = Path("model_config.json")
        if config_file.exists():
            with open(config_file, 'r', encoding='utf-8') as f:
                config = json.load(f)
        else:
            config = {}
        
        config.update(config_update)
        
        with open(config_file, 'w', encoding='utf-8') as f:
            json.dump(config, f, indent=2, ensure_ascii=False)
    
    def get_retraining_status(self) -> Dict[str, Any]:
        """Получение статуса переобучения"""
        recent_retrainings = [
            r for r in self.retraining_history
            if datetime.fromisoformat(r["timestamp"]) > datetime.now() - timedelta(days=7)
        ]
        
        return {
            "is_monitoring": self.is_running,
            "total_retrainings": len(self.retraining_history),
            "recent_retrainings": recent_retrainings,
            "config": self.config,
            "last_check": datetime.now().isoformat()
        }
    
    def manual_retraining(self, reason: str = "manual"):
        """Ручной запуск переобучения"""
        logger.info(f"Manual retraining triggered: {reason}")
        self._trigger_retraining(f"manual_{reason}")

# Глобальная система автоматического переобучения
auto_retraining_system = AutoRetrainingSystem()

def start_auto_retraining(config: Dict[str, Any] = None):
    """Запуск системы автоматического переобучения"""
    if config:
        auto_retraining_system.config.update(config)
    
    auto_retraining_system.start_monitoring()
    return auto_retraining_system

def stop_auto_retraining():
    """Остановка системы автоматического переобучения"""
    auto_retraining_system.stop_monitoring()

def get_retraining_status() -> Dict[str, Any]:
    """Получение статуса переобучения"""
    return auto_retraining_system.get_retraining_status()

def trigger_manual_retraining(reason: str = "manual"):
    """Ручной запуск переобучения"""
    auto_retraining_system.manual_retraining(reason)
