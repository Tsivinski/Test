"""
Standardized training script with MLflow integration
"""

import os
import json
import torch
import torch.nn as nn
import torch.optim as optim
from sklearn.model_selection import train_test_split
from sklearn.metrics import accuracy_score, f1_score, roc_auc_score
import numpy as np
import pandas as pd
from pathlib import Path
import time

from src.ml.mlflow_client import mlflow_client
from src.monitoring.logging import get_logger
from src.monitoring.metrics import track_ml_prediction
from src.ml.multitask_model import MultiTaskNet, prepare_multitask_data

logger = get_logger(__name__)


class StandardTrainer:
    """Standardized trainer with MLflow integration"""
    
    def __init__(self, experiment_name=None):
        # Set seed for reproducibility
        torch.manual_seed(42)
        np.random.seed(42)
        
        self.experiment_name = experiment_name or "pdf_check_auth"
        logger.info(f"Initialized StandardTrainer with experiment: {self.experiment_name}")
    
    def prepare_data(self):
        """Prepare training data"""
        logger.info("Preparing training data...")
        
        try:
            # Load data using existing function
            X, y_dict = prepare_multitask_data()
            
            # Split data
            X_train, X_test, y_auth_train, y_auth_test = train_test_split(
                X, y_dict['authenticity'], test_size=0.2, random_state=42, stratify=y_dict['authenticity']
            )
            
            logger.info(f"Data prepared: train={len(X_train)}, test={len(X_test)}")
            
            return {
                'X_train': X_train,
                'X_test': X_test,
                'y_train': y_auth_train,
                'y_test': y_auth_test,
                'y_dict': y_dict
            }
        except Exception as e:
            logger.error(f"Failed to prepare data: {e}")
            raise
    
    @track_ml_prediction("multitask_training")
    def train_model(self, data, config=None):
        """Train the model with MLflow integration"""
        if config is None:
            config = {
                'learning_rate': 0.001,
                'epochs': 100,
                'batch_size': 32,
                'hidden_size': 128
            }
        
        logger.info("Starting model training...")
        
        try:
            # Start MLflow run
            run_id = mlflow_client.start_run(
                run_name=f"multitask_training_{int(time.time())}",
                tags={
                    'model_type': 'multitask',
                    'experiment': self.experiment_name
                }
            )
            
            # Log parameters
            params = {
                **config,
                'data_size': len(data['X_train']),
                'test_size': len(data['X_test']),
                'feature_count': data['X_train'].shape[1]
            }
            mlflow_client.log_params(params)
            
            # Create model
            model = MultiTaskNet(
                input_size=data['X_train'].shape[1],
                num_banks=10  # Default number of banks
            )
            
            # Setup training
            criterion = nn.BCELoss()
            optimizer = optim.Adam(model.parameters(), lr=config['learning_rate'])
            
            # Training loop
            model.train()
            best_accuracy = 0
            
            for epoch in range(config['epochs']):
                optimizer.zero_grad()
                
                # Forward pass
                outputs = model(torch.FloatTensor(data['X_train']))
                loss = criterion(outputs['authenticity'], torch.FloatTensor(data['y_train']))
                
                # Backward pass
                loss.backward()
                optimizer.step()
                
                # Log metrics every 10 epochs
                if epoch % 10 == 0:
                    with torch.no_grad():
                        model.eval()
                        test_outputs = model(torch.FloatTensor(data['X_test']))
                        test_loss = criterion(test_outputs['authenticity'], torch.FloatTensor(data['y_test']))
                        
                        # Calculate accuracy
                        predictions = (test_outputs['authenticity'] > 0.5).float()
                        accuracy = (predictions == torch.FloatTensor(data['y_test'])).float().mean()
                        
                        metrics = {
                            "train_loss": float(loss.item()),
                            "test_loss": float(test_loss.item()),
                            "accuracy": float(accuracy.item())
                        }
                        
                        mlflow_client.log_metrics(metrics)
                        
                        if accuracy.item() > best_accuracy:
                            best_accuracy = accuracy.item()
                        
                        model.train()
                        
                        logger.info(f"Epoch {epoch}: train_loss={loss.item():.4f}, test_loss={test_loss.item():.4f}, accuracy={accuracy.item():.4f}")
            
            # Final evaluation
            model.eval()
            with torch.no_grad():
                final_outputs = model(torch.FloatTensor(data['X_test']))
                final_predictions = (final_outputs['authenticity'] > 0.5).float()
                final_accuracy = (final_predictions == torch.FloatTensor(data['y_test'])).float().mean()
                
                final_metrics = {
                    "final_accuracy": float(final_accuracy.item()),
                    "best_accuracy": float(best_accuracy)
                }
                
                mlflow_client.log_metrics(final_metrics)
            
            # Save model locally
            model_path = "models/multitask_model.pt"
            os.makedirs(os.path.dirname(model_path), exist_ok=True)
            torch.save({
                'model_state_dict': model.state_dict(),
                'input_size': data['X_train'].shape[1],
                'num_banks': 10,
                'config': config
            }, model_path)
            
            # Log model to MLflow
            mlflow_client.log_model(
                model=model,
                model_name="multitask_model",
                model_type="pytorch"
            )
            
            # End run
            mlflow_client.end_run()
            
            logger.info(f"Training completed! Final accuracy: {final_accuracy.item():.4f}")
            return model
            
        except Exception as e:
            logger.error(f"Training failed: {e}")
            mlflow_client.end_run(status="FAILED")
            raise


def main():
    """Main training function"""
    try:
        # Initialize trainer
        trainer = StandardTrainer()
        
        # Prepare data
        data = trainer.prepare_data()
        
        # Train model
        model = trainer.train_model(data)
        
        logger.info("Training pipeline completed successfully!")
        
    except Exception as e:
        logger.error(f"Training pipeline failed: {e}")
        raise


if __name__ == "__main__":
    main()
