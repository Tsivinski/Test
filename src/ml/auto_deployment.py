#!/usr/bin/env python3
"""
Система автоматического деплоя ML моделей.
"""

import os
import json
import shutil
import time
from datetime import datetime
from typing import Dict, List, Any, Optional
from pathlib import Path
import logging

# Настройка логирования
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class ModelDeploymentSystem:
    """Система автоматического деплоя моделей"""
    
    def __init__(self, config: Dict[str, Any] = None):
        self.config = config or self._default_config()
        self.deployment_history = []
        self.current_model = None
        
        # Создаем директории
        self.deployment_dir = Path("deployment_data")
        self.deployment_dir.mkdir(exist_ok=True)
        
        self.models_dir = Path("models")
        self.models_dir.mkdir(exist_ok=True)
        
        self.backup_dir = Path("model_backups")
        self.backup_dir.mkdir(exist_ok=True)
        
        self.history_file = self.deployment_dir / "deployment_history.json"
        self.config_file = self.deployment_dir / "model_config.json"
        
        self.load_history()
        self.load_current_config()
    
    def _default_config(self) -> Dict[str, Any]:
        """Конфигурация по умолчанию"""
        return {
            "deployment_settings": {
                "auto_deploy": True,
                "deployment_threshold": 0.85,
                "rollback_on_failure": True,
                "backup_models": True,
                "validation_required": True
            },
            "model_validation": {
                "accuracy_threshold": 0.8,
                "latency_threshold_ms": 1000,
                "memory_threshold_mb": 1000,
                "inference_tests": True
            },
            "deployment_strategy": {
                "strategy": "blue_green",  # blue_green, canary, rolling
                "canary_percentage": 10,
                "rollback_threshold": 0.1
            },
            "monitoring": {
                "health_check_interval_minutes": 5,
                "performance_monitoring": True,
                "alert_on_degradation": True
            }
        }
    
    def load_history(self):
        """Загрузка истории деплоя"""
        if self.history_file.exists():
            with open(self.history_file, 'r', encoding='utf-8') as f:
                self.deployment_history = json.load(f)
        else:
            self.deployment_history = []
    
    def save_history(self):
        """Сохранение истории деплоя"""
        with open(self.history_file, 'w', encoding='utf-8') as f:
            json.dump(self.deployment_history, f, indent=2, ensure_ascii=False)
    
    def load_current_config(self):
        """Загрузка текущей конфигурации модели"""
        if self.config_file.exists():
            with open(self.config_file, 'r', encoding='utf-8') as f:
                self.current_model = json.load(f)
        else:
            self.current_model = None
    
    def save_current_config(self):
        """Сохранение текущей конфигурации модели"""
        with open(self.config_file, 'w', encoding='utf-8') as f:
            json.dump(self.current_model, f, indent=2, ensure_ascii=False)
    
    def deploy_model(self, model_path: str, model_metadata: Dict[str, Any], 
                    force: bool = False) -> Dict[str, Any]:
        """Деплой модели"""
        logger.info(f"Starting deployment of model: {model_path}")
        
        deployment_record = {
            "timestamp": datetime.now().isoformat(),
            "model_path": model_path,
            "metadata": model_metadata,
            "status": "started",
            "deployment_id": f"deploy_{int(time.time())}"
        }
        
        try:
            # 1. Валидация модели
            if not force and not self._validate_model(model_path, model_metadata):
                deployment_record["status"] = "failed"
                deployment_record["error"] = "Model validation failed"
                self.deployment_history.append(deployment_record)
                self.save_history()
                return deployment_record
            
            # 2. Создание бэкапа текущей модели
            if self.config["deployment_settings"]["backup_models"] and self.current_model:
                self._backup_current_model()
            
            # 3. Деплой новой модели
            deployment_result = self._execute_deployment(model_path, model_metadata)
            
            if deployment_result["success"]:
                # 4. Обновление конфигурации
                self._update_model_config(model_path, model_metadata)
                
                # 5. Валидация деплоя
                if self._validate_deployment():
                    deployment_record["status"] = "completed"
                    deployment_record["deployed_at"] = datetime.now().isoformat()
                    logger.info("Model deployment completed successfully")
                else:
                    deployment_record["status"] = "failed"
                    deployment_record["error"] = "Deployment validation failed"
                    if self.config["deployment_settings"]["rollback_on_failure"]:
                        self._rollback_deployment()
            else:
                deployment_record["status"] = "failed"
                deployment_record["error"] = deployment_result["error"]
                
        except Exception as e:
            deployment_record["status"] = "failed"
            deployment_record["error"] = str(e)
            logger.error(f"Model deployment failed: {e}")
            
            if self.config["deployment_settings"]["rollback_on_failure"]:
                self._rollback_deployment()
        
        finally:
            deployment_record["completed_at"] = datetime.now().isoformat()
            self.deployment_history.append(deployment_record)
            self.save_history()
        
        return deployment_record
    
    def _validate_model(self, model_path: str, metadata: Dict[str, Any]) -> bool:
        """Валидация модели перед деплоем"""
        logger.info("Validating model...")
        
        # Проверяем существование файла
        if not Path(model_path).exists():
            logger.error(f"Model file not found: {model_path}")
            return False
        
        # Проверяем метрики производительности
        performance = metadata.get("performance", {})
        
        if performance.get("accuracy", 0) < self.config["model_validation"]["accuracy_threshold"]:
            logger.error(f"Model accuracy too low: {performance.get('accuracy', 0)}")
            return False
        
        if performance.get("latency_ms", 0) > self.config["model_validation"]["latency_threshold_ms"]:
            logger.error(f"Model latency too high: {performance.get('latency_ms', 0)}ms")
            return False
        
        # Проверяем размер модели
        model_size_mb = Path(model_path).stat().st_size / (1024 * 1024)
        if model_size_mb > self.config["model_validation"]["memory_threshold_mb"]:
            logger.error(f"Model size too large: {model_size_mb:.2f}MB")
            return False
        
        # Тесты инференса
        if self.config["model_validation"]["inference_tests"]:
            if not self._test_model_inference(model_path):
                logger.error("Model inference tests failed")
                return False
        
        logger.info("Model validation passed")
        return True
    
    def _test_model_inference(self, model_path: str) -> bool:
        """Тестирование инференса модели"""
        try:
            import torch
            
            # Загружаем модель
            model = torch.load(model_path, map_location='cpu')
            
            # Создаем тестовые данные
            test_input = torch.randn(1, 10)  # Примерный размер входа
            
            # Тестируем инференс
            with torch.no_grad():
                output = model(test_input) if callable(model) else model
            
            logger.info("Model inference test passed")
            return True
            
        except Exception as e:
            logger.error(f"Model inference test failed: {e}")
            return False
    
    def _execute_deployment(self, model_path: str, metadata: Dict[str, Any]) -> Dict[str, Any]:
        """Выполнение деплоя модели"""
        logger.info("Executing model deployment...")
        
        try:
            # Копируем модель в production директорию
            production_path = self.models_dir / "production_model.pt"
            shutil.copy2(model_path, production_path)
            
            # Создаем симлинк для текущей модели
            current_model_link = self.models_dir / "current_model.pt"
            if current_model_link.exists():
                current_model_link.unlink()
            current_model_link.symlink_to(production_path)
            
            # Создаем метаданные деплоя
            deployment_metadata = {
                "model_path": str(production_path),
                "original_path": model_path,
                "deployed_at": datetime.now().isoformat(),
                "metadata": metadata
            }
            
            metadata_file = self.models_dir / "deployment_metadata.json"
            with open(metadata_file, 'w', encoding='utf-8') as f:
                json.dump(deployment_metadata, f, indent=2, ensure_ascii=False)
            
            logger.info(f"Model deployed to: {production_path}")
            return {"success": True, "deployment_path": str(production_path)}
            
        except Exception as e:
            logger.error(f"Deployment execution failed: {e}")
            return {"success": False, "error": str(e)}
    
    def _backup_current_model(self):
        """Создание бэкапа текущей модели"""
        if not self.current_model:
            return
        
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        backup_path = self.backup_dir / f"model_backup_{timestamp}.pt"
        
        try:
            current_model_path = self.current_model.get("model_path")
            if current_model_path and Path(current_model_path).exists():
                shutil.copy2(current_model_path, backup_path)
                
                # Сохраняем метаданные бэкапа
                backup_metadata = {
                    "backup_path": str(backup_path),
                    "original_path": current_model_path,
                    "backup_timestamp": timestamp,
                    "original_metadata": self.current_model
                }
                
                backup_metadata_file = self.backup_dir / f"backup_metadata_{timestamp}.json"
                with open(backup_metadata_file, 'w', encoding='utf-8') as f:
                    json.dump(backup_metadata, f, indent=2, ensure_ascii=False)
                
                logger.info(f"Model backup created: {backup_path}")
            else:
                logger.warning("No current model to backup")
                
        except Exception as e:
            logger.error(f"Backup creation failed: {e}")
    
    def _update_model_config(self, model_path: str, metadata: Dict[str, Any]):
        """Обновление конфигурации модели"""
        self.current_model = {
            "model_path": model_path,
            "metadata": metadata,
            "deployed_at": datetime.now().isoformat(),
            "version": metadata.get("version", "1.0.0")
        }
        
        self.save_current_config()
        logger.info("Model configuration updated")
    
    def _validate_deployment(self) -> bool:
        """Валидация деплоя"""
        logger.info("Validating deployment...")
        
        try:
            # Проверяем, что модель загружается
            current_model_path = self.current_model.get("model_path")
            if not current_model_path or not Path(current_model_path).exists():
                logger.error("Deployed model not found")
                return False
            
            # Тестируем инференс
            if not self._test_model_inference(current_model_path):
                logger.error("Deployed model inference test failed")
                return False
            
            logger.info("Deployment validation passed")
            return True
            
        except Exception as e:
            logger.error(f"Deployment validation failed: {e}")
            return False
    
    def _rollback_deployment(self):
        """Откат деплоя"""
        logger.info("Rolling back deployment...")
        
        try:
            # Находим последний бэкап
            backup_files = list(self.backup_dir.glob("model_backup_*.pt"))
            if not backup_files:
                logger.error("No backup found for rollback")
                return False
            
            # Сортируем по времени создания
            latest_backup = max(backup_files, key=lambda x: x.stat().st_mtime)
            
            # Восстанавливаем модель
            production_path = self.models_dir / "production_model.pt"
            shutil.copy2(latest_backup, production_path)
            
            # Обновляем симлинк
            current_model_link = self.models_dir / "current_model.pt"
            if current_model_link.exists():
                current_model_link.unlink()
            current_model_link.symlink_to(production_path)
            
            logger.info(f"Deployment rolled back to: {latest_backup}")
            return True
            
        except Exception as e:
            logger.error(f"Rollback failed: {e}")
            return False
    
    def get_deployment_status(self) -> Dict[str, Any]:
        """Получение статуса деплоя"""
        recent_deployments = [
            d for d in self.deployment_history
            if datetime.fromisoformat(d["timestamp"]) > datetime.now() - timedelta(days=7)
        ]
        
        return {
            "current_model": self.current_model,
            "recent_deployments": recent_deployments,
            "total_deployments": len(self.deployment_history),
            "config": self.config,
            "last_check": datetime.now().isoformat()
        }
    
    def list_available_models(self) -> List[Dict[str, Any]]:
        """Список доступных моделей"""
        models = []
        
        # Модели в основной директории
        for model_file in self.models_dir.glob("*.pt"):
            models.append({
                "path": str(model_file),
                "size_mb": model_file.stat().st_size / (1024 * 1024),
                "modified": datetime.fromtimestamp(model_file.stat().st_mtime).isoformat(),
                "type": "production" if "production" in model_file.name else "development"
            })
        
        # Бэкапы
        for backup_file in self.backup_dir.glob("model_backup_*.pt"):
            models.append({
                "path": str(backup_file),
                "size_mb": backup_file.stat().st_size / (1024 * 1024),
                "modified": datetime.fromtimestamp(backup_file.stat().st_mtime).isoformat(),
                "type": "backup"
            })
        
        return sorted(models, key=lambda x: x["modified"], reverse=True)

# Глобальная система деплоя
deployment_system = ModelDeploymentSystem()

def deploy_model(model_path: str, metadata: Dict[str, Any], force: bool = False) -> Dict[str, Any]:
    """Деплой модели"""
    return deployment_system.deploy_model(model_path, metadata, force)

def get_deployment_status() -> Dict[str, Any]:
    """Получение статуса деплоя"""
    return deployment_system.get_deployment_status()

def list_available_models() -> List[Dict[str, Any]]:
    """Список доступных моделей"""
    return deployment_system.list_available_models()

def rollback_deployment() -> bool:
    """Откат деплоя"""
    return deployment_system._rollback_deployment()
