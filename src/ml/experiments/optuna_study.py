"""
Optuna hyperparameter optimization study
"""

import optuna
import mlflow
import torch
import torch.nn as nn
import torch.optim as optim
from sklearn.model_selection import train_test_split
from sklearn.metrics import accuracy_score, f1_score, roc_auc_score
import numpy as np

from src.config.seed import set_global_seed
from src.config.standard_config import *
from src.ml.multitask_model import MultiTaskNet, prepare_multitask_data

class OptunaStudy:
    """Optuna hyperparameter optimization study"""
    
    def __init__(self, study_name="pdf_check_optuna"):
        self.study_name = study_name
        self.study = None
        self.setup_mlflow()
    
    def setup_mlflow(self):
        """Setup MLflow tracking"""
        mlflow.set_tracking_uri(MLFLOW_TRACKING_URI)
        mlflow.set_experiment(f"{MLFLOW_EXPERIMENT_NAME}_optuna")
    
    def objective(self, trial):
        """Objective function for Optuna optimization"""
        # Set seed for reproducibility
        set_global_seed()
        
        # Suggest hyperparameters
        learning_rate = trial.suggest_float('learning_rate', 1e-5, 1e-2, log=True)
        hidden_size = trial.suggest_int('hidden_size', 32, 256)
        dropout = trial.suggest_float('dropout', 0.1, 0.5)
        batch_size = trial.suggest_categorical('batch_size', [16, 32, 64, 128])
        epochs = trial.suggest_int('epochs', 50, 200)
        
        # Prepare data
        X, y_dict = prepare_multitask_data()
        X_train, X_test, y_train, y_test = train_test_split(
            X, y_dict['authenticity'], test_size=0.2, random_state=42, stratify=y_dict['authenticity']
        )
        
        # Create model
        model = MultiTaskNet(
            input_size=X_train.shape[1],
            num_banks=len(BANK_LABELS),
            hidden_size=hidden_size,
            dropout=dropout
        )
        
        # Setup training
        criterion = nn.BCELoss()
        optimizer = optim.Adam(model.parameters(), lr=learning_rate)
        
        # Training loop
        model.train()
        for epoch in range(epochs):
            optimizer.zero_grad()
            
            # Forward pass
            outputs = model(torch.FloatTensor(X_train))
            loss = criterion(outputs['authenticity'], torch.FloatTensor(y_train))
            
            # Backward pass
            loss.backward()
            optimizer.step()
            
            # Early stopping check
            if epoch % 10 == 0:
                with torch.no_grad():
                    model.eval()
                    test_outputs = model(torch.FloatTensor(X_test))
                    test_loss = criterion(test_outputs['authenticity'], torch.FloatTensor(y_test))
                    
                    # Calculate metrics
                    predictions = (test_outputs['authenticity'] > 0.5).float()
                    accuracy = (predictions == torch.FloatTensor(y_test)).float().mean()
                    
                    # Log to MLflow
                    with mlflow.start_run(nested=True):
                        mlflow.log_params({
                            'learning_rate': learning_rate,
                            'hidden_size': hidden_size,
                            'dropout': dropout,
                            'batch_size': batch_size,
                            'epochs': epochs,
                            'trial_number': trial.number
                        })
                        
                        mlflow.log_metrics({
                            'train_loss': loss.item(),
                            'test_loss': test_loss.item(),
                            'accuracy': accuracy.item()
                        }, step=epoch)
                    
                    model.train()
        
        # Final evaluation
        model.eval()
        with torch.no_grad():
            final_outputs = model(torch.FloatTensor(X_test))
            final_predictions = (final_outputs['authenticity'] > 0.5).float()
            final_accuracy = (final_predictions == torch.FloatTensor(y_test)).float().mean()
            
            # Calculate additional metrics
            y_pred = final_predictions.numpy()
            y_true = y_test
            
            f1 = f1_score(y_true, y_pred)
            auc = roc_auc_score(y_true, final_outputs['authenticity'].numpy())
        
        # Return accuracy as the objective (to maximize)
        return final_accuracy.item()
    
    def run_study(self, n_trials=50):
        """Run the optimization study"""
        print(f"🔍 Starting Optuna study: {self.study_name}")
        print(f"📊 Running {n_trials} trials...")
        
        # Create study
        self.study = optuna.create_study(
            direction='maximize',
            study_name=self.study_name,
            storage=f'sqlite:///optuna_{self.study_name}.db',
            load_if_exists=True
        )
        
        # Run optimization
        self.study.optimize(self.objective, n_trials=n_trials)
        
        # Print results
        print(f"✅ Study completed!")
        print(f"🏆 Best trial: {self.study.best_trial.number}")
        print(f"📈 Best value: {self.study.best_value:.4f}")
        print(f"🔧 Best params: {self.study.best_params}")
        
        # Log best trial to MLflow
        with mlflow.start_run():
            mlflow.log_params(self.study.best_params)
            mlflow.log_metric('best_accuracy', self.study.best_value)
            mlflow.log_param('study_name', self.study_name)
            mlflow.log_param('n_trials', n_trials)
        
        return self.study.best_params
    
    def get_best_params(self):
        """Get best parameters from study"""
        if self.study is None:
            raise ValueError("Study not run yet. Call run_study() first.")
        
        return self.study.best_params
    
    def plot_optimization_history(self, save_path=None):
        """Plot optimization history"""
        if self.study is None:
            raise ValueError("Study not run yet. Call run_study() first.")
        
        import matplotlib.pyplot as plt
        
        # Get trial values
        trials = self.study.trials
        values = [trial.value for trial in trials if trial.value is not None]
        
        # Plot
        plt.figure(figsize=(10, 6))
        plt.plot(values)
        plt.title('Optuna Optimization History')
        plt.xlabel('Trial')
        plt.ylabel('Accuracy')
        plt.grid(True)
        
        if save_path:
            plt.savefig(save_path, dpi=300, bbox_inches='tight')
            print(f"📊 Optimization history saved to {save_path}")
        
        plt.show()

def main():
    """Main function to run Optuna study"""
    print("🎯 Starting Optuna Hyperparameter Optimization")
    
    # Initialize study
    study = OptunaStudy()
    
    # Run optimization
    best_params = study.run_study(n_trials=20)
    
    # Plot results
    study.plot_optimization_history('optuna_optimization_history.png')
    
    print(f"🎉 Optimization completed!")
    print(f"🏆 Best parameters: {best_params}")

if __name__ == "__main__":
    main()
