"""
MLflow integration for PDF Check Auth Bot.
"""
import os
import mlflow
import mlflow.sklearn
import mlflow.pytorch
from typing import Dict, Any, Optional, List
import pandas as pd
import numpy as np

from src.config import (
    MLFLOW_TRACKING_URI, MLFLOW_EXPERIMENT_NAME, MLFLOW_ARTIFACT_ROOT
)
from src.monitoring.logging import get_logger

logger = get_logger(__name__)


class MLflowClient:
    """MLflow client for experiment tracking and model management."""
    
    def __init__(self):
        self.tracking_uri = MLFLOW_TRACKING_URI
        self.experiment_name = MLFLOW_EXPERIMENT_NAME
        self.artifact_root = MLFLOW_ARTIFACT_ROOT
        
        # Set MLflow tracking URI
        mlflow.set_tracking_uri(self.tracking_uri)
        
        # Set or create experiment
        self._setup_experiment()
        
        logger.info("MLflow client initialized", extra={
            'extra_fields': {
                'tracking_uri': self.tracking_uri,
                'experiment_name': self.experiment_name,
                'artifact_root': self.artifact_root
            }
        })
    
    def _setup_experiment(self):
        """Setup MLflow experiment."""
        try:
            experiment = mlflow.get_experiment_by_name(self.experiment_name)
            if experiment is None:
                experiment_id = mlflow.create_experiment(
                    name=self.experiment_name,
                    artifact_location=self.artifact_root
                )
                logger.info(f"Created new MLflow experiment: {self.experiment_name}")
            else:
                experiment_id = experiment.experiment_id
                logger.info(f"Using existing MLflow experiment: {self.experiment_name}")
            
            mlflow.set_experiment(self.experiment_name)
            self.experiment_id = experiment_id
            
        except Exception as e:
            logger.error(f"Failed to setup MLflow experiment: {e}")
            raise
    
    def start_run(self, run_name: Optional[str] = None, tags: Optional[Dict[str, str]] = None) -> str:
        """Start a new MLflow run."""
        try:
            run = mlflow.start_run(run_name=run_name, tags=tags)
            run_id = run.info.run_id
            
            logger.info(f"Started MLflow run: {run_id}", extra={
                'extra_fields': {
                    'run_name': run_name,
                    'run_id': run_id,
                    'tags': tags
                }
            })
            
            return run_id
            
        except Exception as e:
            logger.error(f"Failed to start MLflow run: {e}")
            raise
    
    def end_run(self, status: str = "FINISHED"):
        """End current MLflow run."""
        try:
            mlflow.end_run(status=status)
            logger.info(f"Ended MLflow run with status: {status}")
        except Exception as e:
            logger.error(f"Failed to end MLflow run: {e}")
            raise
    
    def log_params(self, params: Dict[str, Any]):
        """Log parameters to current run."""
        try:
            mlflow.log_params(params)
            logger.info(f"Logged parameters: {list(params.keys())}")
        except Exception as e:
            logger.error(f"Failed to log parameters: {e}")
            raise
    
    def log_metrics(self, metrics: Dict[str, float]):
        """Log metrics to current run."""
        try:
            mlflow.log_metrics(metrics)
            logger.info(f"Logged metrics: {list(metrics.keys())}")
        except Exception as e:
            logger.error(f"Failed to log metrics: {e}")
            raise
    
    def log_model(self, model, model_name: str, model_type: str = "pytorch"):
        """Log model to current run."""
        try:
            if model_type == "pytorch":
                mlflow.pytorch.log_model(
                    pytorch_model=model,
                    artifact_path=model_name,
                    registered_model_name=f"{model_name}_v{self._get_next_version(model_name)}"
                )
            elif model_type == "sklearn":
                mlflow.sklearn.log_model(
                    sk_model=model,
                    artifact_path=model_name,
                    registered_model_name=f"{model_name}_v{self._get_next_version(model_name)}"
                )
            
            logger.info(f"Logged {model_type} model: {model_name}")
            
        except Exception as e:
            logger.error(f"Failed to log model: {e}")
            raise
    
    def log_artifact(self, local_path: str, artifact_path: Optional[str] = None):
        """Log artifact to current run."""
        try:
            mlflow.log_artifact(local_path, artifact_path)
            logger.info(f"Logged artifact: {local_path}")
        except Exception as e:
            logger.error(f"Failed to log artifact: {e}")
            raise
    
    def log_dataframe(self, df: pd.DataFrame, name: str, format: str = "csv"):
        """Log DataFrame as artifact."""
        try:
            if format == "csv":
                df.to_csv(f"{name}.csv", index=False)
                mlflow.log_artifact(f"{name}.csv")
            elif format == "parquet":
                df.to_parquet(f"{name}.parquet", index=False)
                mlflow.log_artifact(f"{name}.parquet")
            
            logger.info(f"Logged DataFrame: {name} ({format})")
            
        except Exception as e:
            logger.error(f"Failed to log DataFrame: {e}")
            raise
    
    def log_figure(self, figure, name: str):
        """Log matplotlib figure as artifact."""
        try:
            mlflow.log_figure(figure, f"{name}.png")
            logger.info(f"Logged figure: {name}")
        except Exception as e:
            logger.error(f"Failed to log figure: {e}")
            raise
    
    def _get_next_version(self, model_name: str) -> int:
        """Get next version number for model."""
        try:
            client = mlflow.tracking.MlflowClient()
            versions = client.get_latest_versions(model_name)
            if versions:
                latest_version = max([int(v.version) for v in versions])
                return latest_version + 1
            else:
                return 1
        except Exception:
            return 1
    
    def get_best_model(self, model_name: str, metric: str = "accuracy", ascending: bool = False) -> Optional[str]:
        """Get best model based on metric."""
        try:
            client = mlflow.tracking.MlflowClient()
            
            # Search runs for the model
            runs = client.search_runs(
                experiment_ids=[self.experiment_id],
                filter_string=f"tags.model_name = '{model_name}'",
                order_by=[f"metrics.{metric} {'ASC' if ascending else 'DESC'}"]
            )
            
            if runs:
                best_run = runs[0]
                model_uri = f"runs:/{best_run.info.run_id}/model"
                logger.info(f"Found best model: {model_uri}")
                return model_uri
            else:
                logger.warning(f"No runs found for model: {model_name}")
                return None
                
        except Exception as e:
            logger.error(f"Failed to get best model: {e}")
            return None
    
    def load_model(self, model_uri: str, model_type: str = "pytorch"):
        """Load model from MLflow."""
        try:
            if model_type == "pytorch":
                model = mlflow.pytorch.load_model(model_uri)
            elif model_type == "sklearn":
                model = mlflow.sklearn.load_model(model_uri)
            else:
                raise ValueError(f"Unsupported model type: {model_type}")
            
            logger.info(f"Loaded model from: {model_uri}")
            return model
            
        except Exception as e:
            logger.error(f"Failed to load model: {e}")
            raise
    
    def log_training_results(
        self,
        model,
        model_name: str,
        metrics: Dict[str, float],
        params: Dict[str, Any],
        tags: Optional[Dict[str, str]] = None,
        artifacts: Optional[List[str]] = None
    ):
        """Log complete training results."""
        try:
            # Start run
            run_id = self.start_run(run_name=f"train_{model_name}", tags=tags)
            
            # Log parameters and metrics
            self.log_params(params)
            self.log_metrics(metrics)
            
            # Log model
            self.log_model(model, model_name)
            
            # Log artifacts
            if artifacts:
                for artifact in artifacts:
                    self.log_artifact(artifact)
            
            # End run
            self.end_run()
            
            logger.info(f"Logged training results for {model_name}")
            return run_id
            
        except Exception as e:
            logger.error(f"Failed to log training results: {e}")
            raise
    
    def search_runs(
        self,
        filter_string: Optional[str] = None,
        order_by: Optional[List[str]] = None,
        max_results: int = 100
    ) -> List[Dict[str, Any]]:
        """Search runs with filters."""
        try:
            client = mlflow.tracking.MlflowClient()
            runs = client.search_runs(
                experiment_ids=[self.experiment_id],
                filter_string=filter_string,
                order_by=order_by,
                max_results=max_results
            )
            
            # Convert to list of dictionaries
            run_data = []
            for run in runs:
                run_info = {
                    'run_id': run.info.run_id,
                    'status': run.info.status,
                    'start_time': run.info.start_time,
                    'end_time': run.info.end_time,
                    'metrics': run.data.metrics,
                    'params': run.data.params,
                    'tags': run.data.tags
                }
                run_data.append(run_info)
            
            logger.info(f"Found {len(run_data)} runs")
            return run_data
            
        except Exception as e:
            logger.error(f"Failed to search runs: {e}")
            return []


# Global MLflow client instance
mlflow_client = MLflowClient()
