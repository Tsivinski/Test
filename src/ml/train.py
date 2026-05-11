"""
Standardized training script with MLflow integration
"""

import os
import json
import torch
import torch.nn as nn
import torch.optim as optim
from sklearn.model_selection import train_test_split, cross_val_score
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
    
    def train_model(self, data, config=None):
        """Train the model"""
        if config is None:
            config = MODEL_CONFIG
        
        print("🚀 Starting model training...")
        
        with mlflow.start_run():
            # Log parameters
            mlflow.log_params(config)
            mlflow.log_params({
                'data_size': len(data['X_train']),
                'test_size': len(data['X_test']),
                'feature_count': data['X_train'].shape[1]
            })
            
            # Create model
            model = MultiTaskNet(
                input_size=data['X_train'].shape[1],
                num_banks=len(BANK_LABELS)
            )
            
            # Setup training
            criterion = nn.BCELoss()
            optimizer = optim.Adam(model.parameters(), lr=config['learning_rate'])
            
            # Training loop
            model.train()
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
                        
                        mlflow.log_metrics({
                            'train_loss': loss.item(),
                            'test_loss': test_loss.item(),
                            'accuracy': accuracy.item()
                        }, step=epoch)
                        
                        print(f"Epoch {epoch}: Loss={loss.item():.4f}, Test Loss={test_loss.item():.4f}, Accuracy={accuracy.item():.4f}")
                        
                        model.train()
            
            # Final evaluation
            model.eval()
            with torch.no_grad():
                final_outputs = model(torch.FloatTensor(data['X_test']))
                final_predictions = (final_outputs['authenticity'] > 0.5).float()
                final_accuracy = (final_predictions == torch.FloatTensor(data['y_test'])).float().mean()
                
                mlflow.log_metrics({
                    'final_accuracy': final_accuracy.item()
                })
            
            # Save model
            model_path = MODELS_DIR / "standard_model.pt"
            MODELS_DIR.mkdir(exist_ok=True)
            
            torch.save({
                'model_state_dict': model.state_dict(),
                'input_size': data['X_train'].shape[1],
                'num_banks': len(BANK_LABELS),
                'config': config
            }, model_path)
            
            # Log model to MLflow
            mlflow.pytorch.log_model(
                model,
                "model",
                registered_model_name="pdf_check_standard"
            )
            
            print(f"✅ Model saved to {model_path}")
            print(f"📊 Final accuracy: {final_accuracy.item():.4f}")
            
            return model, final_accuracy.item()

def main():
    """Main training function"""
    print("🎯 Starting Standard ML Training Pipeline")
    
    # Initialize trainer
    trainer = StandardTrainer()
    
    # Prepare data
    data = trainer.prepare_data()
    
    # Train model
    model, accuracy = trainer.train_model(data)
    
    print(f"🎉 Training completed with accuracy: {accuracy:.4f}")

if __name__ == "__main__":
    main()
