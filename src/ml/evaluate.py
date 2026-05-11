"""
Model evaluation script
"""

import torch
import numpy as np
import matplotlib.pyplot as plt
from sklearn.metrics import (
    accuracy_score, precision_score, recall_score, f1_score,
    roc_auc_score, confusion_matrix, classification_report
)
from pathlib import Path
import json

from src.config.standard_config import *
from src.ml.multitask_model import MultiTaskNet, prepare_multitask_data

class ModelEvaluator:
    """Model evaluation utilities"""
    
    def __init__(self, model_path=None):
        self.model_path = model_path or MODELS_DIR / "standard_model.pt"
        self.model = None
        self.load_model()
    
    def load_model(self):
        """Load trained model"""
        if not self.model_path.exists():
            raise FileNotFoundError(f"Model not found at {self.model_path}")
        
        checkpoint = torch.load(self.model_path, map_location='cpu')
        
        self.model = MultiTaskNet(
            input_size=checkpoint['input_size'],
            num_banks=checkpoint['num_banks']
        )
        self.model.load_state_dict(checkpoint['model_state_dict'])
        self.model.eval()
        
        print(f"✅ Model loaded from {self.model_path}")
    
    def evaluate_on_data(self, X, y):
        """Evaluate model on given data"""
        with torch.no_grad():
            outputs = self.model(torch.FloatTensor(X))
            predictions = (outputs['authenticity'] > 0.5).float().numpy()
            probabilities = outputs['authenticity'].numpy()
        
        # Calculate metrics
        accuracy = accuracy_score(y, predictions)
        precision = precision_score(y, predictions)
        recall = recall_score(y, predictions)
        f1 = f1_score(y, predictions)
        auc = roc_auc_score(y, probabilities)
        
        metrics = {
            'accuracy': accuracy,
            'precision': precision,
            'recall': recall,
            'f1_score': f1,
            'auc': auc
        }
        
        return metrics, predictions, probabilities
    
    def generate_report(self, X_test, y_test, save_path=None):
        """Generate comprehensive evaluation report"""
        print("📊 Generating evaluation report...")
        
        # Evaluate model
        metrics, predictions, probabilities = self.evaluate_on_data(X_test, y_test)
        
        # Confusion matrix
        cm = confusion_matrix(y_test, predictions)
        
        # Classification report
        report = classification_report(y_test, predictions, output_dict=True)
        
        # Create report
        evaluation_report = {
            'metrics': metrics,
            'confusion_matrix': cm.tolist(),
            'classification_report': report,
            'model_path': str(self.model_path),
            'test_samples': len(X_test)
        }
        
        # Save report
        if save_path:
            save_path = Path(save_path)
            save_path.parent.mkdir(parents=True, exist_ok=True)
            
            with open(save_path, 'w') as f:
                json.dump(evaluation_report, f, indent=2)
            
            print(f"📄 Report saved to {save_path}")
        
        # Print summary
        print("\n📈 Evaluation Summary:")
        print(f"Accuracy: {metrics['accuracy']:.4f}")
        print(f"Precision: {metrics['precision']:.4f}")
        print(f"Recall: {metrics['recall']:.4f}")
        print(f"F1-Score: {metrics['f1_score']:.4f}")
        print(f"AUC: {metrics['auc']:.4f}")
        
        return evaluation_report
    
    def plot_roc_curve(self, y_true, y_prob, save_path=None):
        """Plot ROC curve"""
        from sklearn.metrics import roc_curve
        
        fpr, tpr, _ = roc_curve(y_true, y_prob)
        auc = roc_auc_score(y_true, y_prob)
        
        plt.figure(figsize=(8, 6))
        plt.plot(fpr, tpr, label=f'ROC Curve (AUC = {auc:.4f})')
        plt.plot([0, 1], [0, 1], 'k--', label='Random')
        plt.xlabel('False Positive Rate')
        plt.ylabel('True Positive Rate')
        plt.title('ROC Curve')
        plt.legend()
        plt.grid(True)
        
        if save_path:
            plt.savefig(save_path, dpi=300, bbox_inches='tight')
            print(f"📊 ROC curve saved to {save_path}")
        
        plt.show()

def main():
    """Main evaluation function"""
    print("🔍 Starting Model Evaluation")
    
    # Prepare test data
    X, y_dict = prepare_multitask_data()
    X_test = X[:100]  # Use first 100 samples for testing
    y_test = y_dict['authenticity'][:100]
    
    # Initialize evaluator
    evaluator = ModelEvaluator()
    
    # Generate report
    report = evaluator.generate_report(
        X_test, y_test,
        save_path=MODELS_DIR / "evaluation_report.json"
    )
    
    # Plot ROC curve
    _, _, probabilities = evaluator.evaluate_on_data(X_test, y_test)
    evaluator.plot_roc_curve(
        y_test, probabilities,
        save_path=MODELS_DIR / "roc_curve.png"
    )
    
    print("✅ Evaluation completed")

if __name__ == "__main__":
    main()
