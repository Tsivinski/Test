#!/usr/bin/env python3
"""
Конфигурация MLflow для experiment tracking.
"""

import mlflow
import mlflow.pytorch
import os
from pathlib import Path

def setup_mlflow():
    """Настроить MLflow"""
    # Создаем директорию для MLflow
    mlflow_dir = Path("mlflow_runs")
    mlflow_dir.mkdir(exist_ok=True)
    
    # Настраиваем tracking URI
    mlflow.set_tracking_uri(f"file://{mlflow_dir.absolute()}")
    
    # Создаем эксперимент
    experiment_name = "pdf_check_auth"
    try:
        experiment_id = mlflow.create_experiment(experiment_name)
    except mlflow.exceptions.MlflowException:
        experiment_id = mlflow.get_experiment_by_name(experiment_name).experiment_id
    
    mlflow.set_experiment(experiment_name)
    return experiment_id

def log_model_metrics(metrics: dict, model_path: str, params: dict = None):
    """Логировать метрики модели"""
    with mlflow.start_run():
        if params:
            mlflow.log_params(params)
        
        mlflow.log_metrics(metrics)
        mlflow.log_artifact(model_path)
        
        # Логируем модель только если это файл модели
        try:
            if model_path.endswith('.pt') or model_path.endswith('.pth'):
                # Загружаем модель для логирования
                import torch
                model = torch.load(model_path, map_location='cpu')
                mlflow.pytorch.log_model(
                    pytorch_model=model,
                    artifact_path="model",
                    registered_model_name="pdf_check_model"
                )
        except Exception as e:
            # Если не удалось загрузить модель, просто логируем артефакт
            print(f"Warning: Could not log model as PyTorch model: {e}")
            mlflow.log_artifact(model_path, artifact_path="model")

def log_data_quality(data_stats: dict):
    """Логировать качество данных"""
    with mlflow.start_run():
        mlflow.log_params({
            "data_rows": data_stats.get("rows", 0),
            "data_columns": data_stats.get("columns", 0),
            "data_size_mb": data_stats.get("size_mb", 0)
        })
        
        mlflow.log_metrics({
            "null_percentage": data_stats.get("null_percentage", 0),
            "duplicate_percentage": data_stats.get("duplicate_percentage", 0)
        })
