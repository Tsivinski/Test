"""
XAI (Explainable AI) Module with SHAP and LIME integration.
Provides interpretability for ML model predictions.
"""

import logging
import numpy as np
from typing import Dict, List, Tuple, Optional, Any
import shap
from lime import lime_tabular
import torch

logger = logging.getLogger(__name__)


class XAIExplainer:
    """
    Unified XAI explainer supporting SHAP and LIME.
    """
    
    def __init__(self, model: Any, feature_names: List[str]):
        """
        Initialize XAI explainer.
        
        Args:
            model: Trained ML model (PyTorch, sklearn, etc.)
            feature_names: List of feature names
        """
        self.model = model
        self.feature_names = feature_names
        self.shap_explainer: Optional[shap.Explainer] = None
        self.lime_explainer: Optional[lime_tabular.LimeTabularExplainer] = None
        
        logger.info(f"Initialized XAI Explainer with {len(feature_names)} features")
    
    def initialize_shap(self, background_data: np.ndarray, method: str = "deep"):
        """
        Initialize SHAP explainer with background data.
        
        Args:
            background_data: Background dataset for SHAP (shape: [n_samples, n_features])
            method: SHAP method - 'deep', 'kernel', 'tree', 'linear'
        """
        try:
            if method == "deep" and isinstance(self.model, torch.nn.Module):
                # DeepExplainer for neural networks
                self.shap_explainer = shap.DeepExplainer(
                    self.model,
                    torch.tensor(background_data, dtype=torch.float32)
                )
            elif method == "kernel":
                # KernelExplainer for any model
                self.shap_explainer = shap.KernelExplainer(
                    self._model_predict,
                    background_data
                )
            elif method == "tree":
                # TreeExplainer for tree-based models
                self.shap_explainer = shap.TreeExplainer(self.model)
            elif method == "linear":
                # LinearExplainer for linear models
                self.shap_explainer = shap.LinearExplainer(
                    self.model,
                    background_data
                )
            else:
                # Default to KernelExplainer
                self.shap_explainer = shap.KernelExplainer(
                    self._model_predict,
                    background_data
                )
            
            logger.info(f"SHAP {method} explainer initialized")
            
        except Exception as e:
            logger.error(f"Failed to initialize SHAP explainer: {e}")
            raise
    
    def initialize_lime(
        self,
        training_data: np.ndarray,
        mode: str = "classification",
        class_names: Optional[List[str]] = None
    ):
        """
        Initialize LIME explainer with training data.
        
        Args:
            training_data: Training dataset (shape: [n_samples, n_features])
            mode: 'classification' or 'regression'
            class_names: List of class names for classification
        """
        try:
            self.lime_explainer = lime_tabular.LimeTabularExplainer(
                training_data=training_data,
                feature_names=self.feature_names,
                class_names=class_names or ['fake', 'authentic'],
                mode=mode,
                discretize_continuous=True
            )
            
            logger.info(f"LIME {mode} explainer initialized")
            
        except Exception as e:
            logger.error(f"Failed to initialize LIME explainer: {e}")
            raise
    
    def explain_shap(
        self,
        X: np.ndarray,
        check_additivity: bool = False
    ) -> Dict[str, Any]:
        """
        Generate SHAP explanation for given input.
        
        Args:
            X: Input features (shape: [n_features] or [batch_size, n_features])
            check_additivity: Whether to check SHAP values additivity
            
        Returns:
            Dict with SHAP values and feature importance
        """
        if self.shap_explainer is None:
            raise ValueError("SHAP explainer not initialized. Call initialize_shap() first.")
        
        try:
            # Ensure 2D array
            if X.ndim == 1:
                X = X.reshape(1, -1)
            
            # Calculate SHAP values
            if isinstance(self.shap_explainer, shap.DeepExplainer):
                X_tensor = torch.tensor(X, dtype=torch.float32)
                shap_values = self.shap_explainer.shap_values(X_tensor)
            else:
                shap_values = self.shap_explainer.shap_values(X)
            
            # Handle multi-class output
            if isinstance(shap_values, list):
                # Take values for positive class (authentic)
                shap_values = shap_values[1]
            
            # Calculate feature importance
            feature_importance = self._calculate_feature_importance(shap_values)
            
            # Prepare response
            result = {
                "shap_values": shap_values.tolist() if isinstance(shap_values, np.ndarray) else shap_values,
                "feature_importance": feature_importance,
                "base_value": float(self.shap_explainer.expected_value) if hasattr(self.shap_explainer, 'expected_value') else 0.0,
                "features": self.feature_names,
            }
            
            logger.info(f"Generated SHAP explanation for {X.shape[0]} samples")
            return result
            
        except Exception as e:
            logger.error(f"Failed to generate SHAP explanation: {e}")
            raise
    
    def explain_lime(
        self,
        X: np.ndarray,
        num_features: int = 10,
        num_samples: int = 5000
    ) -> Dict[str, Any]:
        """
        Generate LIME explanation for given input.
        
        Args:
            X: Input features (shape: [n_features])
            num_features: Number of top features to return
            num_samples: Number of samples for LIME
            
        Returns:
            Dict with LIME explanation
        """
        if self.lime_explainer is None:
            raise ValueError("LIME explainer not initialized. Call initialize_lime() first.")
        
        try:
            # LIME requires 1D input
            if X.ndim > 1:
                X = X.flatten()
            
            # Generate explanation
            explanation = self.lime_explainer.explain_instance(
                X,
                self._model_predict_proba,
                num_features=num_features,
                num_samples=num_samples
            )
            
            # Extract feature importance
            feature_importance = []
            for feature, weight in explanation.as_list():
                feature_importance.append({
                    "feature": feature,
                    "importance": float(weight)
                })
            
            # Sort by absolute importance
            feature_importance = sorted(
                feature_importance,
                key=lambda x: abs(x["importance"]),
                reverse=True
            )
            
            result = {
                "feature_importance": feature_importance[:num_features],
                "prediction_proba": explanation.predict_proba.tolist(),
                "score": float(explanation.score),
                "intercept": float(explanation.intercept[1]) if len(explanation.intercept) > 1 else float(explanation.intercept[0]),
            }
            
            logger.info(f"Generated LIME explanation for input")
            return result
            
        except Exception as e:
            logger.error(f"Failed to generate LIME explanation: {e}")
            raise
    
    def explain(
        self,
        X: np.ndarray,
        method: str = "shap",
        **kwargs
    ) -> Dict[str, Any]:
        """
        Generate explanation using specified method.
        
        Args:
            X: Input features
            method: 'shap' or 'lime'
            **kwargs: Additional arguments for specific explainer
            
        Returns:
            Explanation dict
        """
        if method == "shap":
            return self.explain_shap(X, **kwargs)
        elif method == "lime":
            return self.explain_lime(X, **kwargs)
        else:
            raise ValueError(f"Unknown explanation method: {method}")
    
    def generate_heatmap_data(
        self,
        X: np.ndarray,
        image_shape: Tuple[int, int] = (28, 28)
    ) -> Dict[str, Any]:
        """
        Generate heatmap visualization data for image-like features.
        
        Args:
            X: Input features
            image_shape: Target image shape for heatmap
            
        Returns:
            Heatmap data dict
        """
        try:
            # Get SHAP values
            shap_result = self.explain_shap(X)
            shap_values = np.array(shap_result["shap_values"])
            
            # Normalize to [0, 1]
            shap_normalized = (shap_values - shap_values.min()) / (shap_values.max() - shap_values.min() + 1e-10)
            
            # Reshape to image if possible
            if len(shap_normalized.flatten()) == np.prod(image_shape):
                heatmap = shap_normalized.reshape(image_shape)
            else:
                # Create simplified heatmap
                heatmap = shap_normalized.reshape(-1, 1)
            
            return {
                "heatmap": heatmap.tolist(),
                "shape": list(image_shape),
                "min_value": float(shap_values.min()),
                "max_value": float(shap_values.max()),
            }
            
        except Exception as e:
            logger.error(f"Failed to generate heatmap: {e}")
            return {
                "heatmap": [[0.5] * image_shape[1]] * image_shape[0],
                "shape": list(image_shape),
                "min_value": 0.0,
                "max_value": 1.0,
            }
    
    def _calculate_feature_importance(
        self,
        shap_values: np.ndarray
    ) -> List[Dict[str, Any]]:
        """Calculate feature importance from SHAP values."""
        # Take absolute mean across samples
        if shap_values.ndim > 1:
            importance = np.abs(shap_values).mean(axis=0)
        else:
            importance = np.abs(shap_values)
        
        # Create feature importance list
        feature_importance = []
        for idx, (feature_name, imp) in enumerate(zip(self.feature_names, importance)):
            feature_importance.append({
                "feature": feature_name,
                "importance": float(imp),
                "rank": idx + 1
            })
        
        # Sort by importance
        feature_importance = sorted(
            feature_importance,
            key=lambda x: x["importance"],
            reverse=True
        )
        
        # Update ranks
        for rank, item in enumerate(feature_importance, 1):
            item["rank"] = rank
        
        return feature_importance
    
    def _model_predict(self, X: np.ndarray) -> np.ndarray:
        """Model prediction wrapper for SHAP."""
        try:
            if isinstance(self.model, torch.nn.Module):
                self.model.eval()
                with torch.no_grad():
                    X_tensor = torch.tensor(X, dtype=torch.float32)
                    outputs = self.model(X_tensor)
                    return outputs.numpy()
            else:
                return self.model.predict(X)
        except Exception as e:
            logger.error(f"Model prediction failed: {e}")
            return np.zeros((X.shape[0], 2))
    
    def _model_predict_proba(self, X: np.ndarray) -> np.ndarray:
        """Model probability prediction wrapper for LIME."""
        try:
            if isinstance(self.model, torch.nn.Module):
                self.model.eval()
                with torch.no_grad():
                    X_tensor = torch.tensor(X, dtype=torch.float32)
                    outputs = self.model(X_tensor)
                    # Apply softmax for probabilities
                    probas = torch.softmax(outputs, dim=1)
                    return probas.numpy()
            else:
                if hasattr(self.model, 'predict_proba'):
                    return self.model.predict_proba(X)
                else:
                    # Fallback: convert predictions to probabilities
                    preds = self.model.predict(X)
                    probas = np.zeros((len(preds), 2))
                    probas[np.arange(len(preds)), preds] = 1.0
                    return probas
        except Exception as e:
            logger.error(f"Model probability prediction failed: {e}")
            return np.array([[0.5, 0.5]] * X.shape[0])


# Global explainer instance (initialized on demand)
_global_explainer: Optional[XAIExplainer] = None


def get_xai_explainer(
    model: Any,
    feature_names: List[str],
    background_data: Optional[np.ndarray] = None,
    training_data: Optional[np.ndarray] = None
) -> XAIExplainer:
    """
    Get or create global XAI explainer instance.
    
    Args:
        model: ML model
        feature_names: Feature names
        background_data: Data for SHAP initialization
        training_data: Data for LIME initialization
        
    Returns:
        XAIExplainer instance
    """
    global _global_explainer
    
    if _global_explainer is None:
        _global_explainer = XAIExplainer(model, feature_names)
        
        if background_data is not None:
            _global_explainer.initialize_shap(background_data)
        
        if training_data is not None:
            _global_explainer.initialize_lime(training_data)
    
    return _global_explainer
