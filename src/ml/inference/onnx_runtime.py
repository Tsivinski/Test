"""
ONNX Runtime inference module for optimized ML inference.
Provides 2-5x speedup compared to PyTorch.
"""

import logging
import numpy as np
from pathlib import Path
from typing import Dict, List, Optional, Any, Tuple
import onnxruntime as ort

logger = logging.getLogger(__name__)


class ONNXInferenceEngine:
    """
    ONNX Runtime inference engine for production.
    
    Benefits:
    - 2-5x faster than PyTorch
    - Lower memory footprint
    - Cross-platform compatibility
    - Hardware acceleration support
    """
    
    def __init__(
        self,
        onnx_model_path: str,
        providers: Optional[List[str]] = None
    ):
        """
        Initialize ONNX Runtime engine.
        
        Args:
            onnx_model_path: Path to .onnx model file
            providers: List of execution providers (e.g., ['CPUExecutionProvider'])
                      None = auto-detect best provider
        """
        self.model_path = Path(onnx_model_path)
        
        if not self.model_path.exists():
            raise FileNotFoundError(f"ONNX model not found: {onnx_model_path}")
        
        # Initialize ONNX Runtime session
        self.providers = providers or self._get_best_providers()
        
        session_options = ort.SessionOptions()
        session_options.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
        
        try:
            self.session = ort.InferenceSession(
                str(self.model_path),
                sess_options=session_options,
                providers=self.providers
            )
            
            # Get model metadata
            self.input_names = [inp.name for inp in self.session.get_inputs()]
            self.output_names = [out.name for out in self.session.get_outputs()]
            self.input_shapes = [inp.shape for inp in self.session.get_inputs()]
            self.output_shapes = [out.shape for out in self.session.get_outputs()]
            
            logger.info(f"✅ ONNX Runtime initialized with providers: {self.providers}")
            logger.info(f"   Inputs: {self.input_names}")
            logger.info(f"   Outputs: {self.output_names}")
            
        except Exception as e:
            logger.error(f"Failed to initialize ONNX Runtime: {e}")
            raise
    
    def _get_best_providers(self) -> List[str]:
        """
        Automatically detect best execution providers.
        
        Priority:
        1. CUDAExecutionProvider (NVIDIA GPU)
        2. CoreMLExecutionProvider (Apple Silicon)
        3. CPUExecutionProvider (CPU fallback)
        """
        available_providers = ort.get_available_providers()
        
        # Priority order
        preferred_providers = [
            'CUDAExecutionProvider',  # NVIDIA GPU
            'TensorrtExecutionProvider',  # TensorRT (NVIDIA)
            'CoreMLExecutionProvider',  # Apple Silicon
            'DmlExecutionProvider',  # DirectML (Windows GPU)
            'CPUExecutionProvider',  # CPU fallback
        ]
        
        selected_providers = []
        for provider in preferred_providers:
            if provider in available_providers:
                selected_providers.append(provider)
                if provider != 'CPUExecutionProvider':
                    # Add CPU as fallback
                    selected_providers.append('CPUExecutionProvider')
                break
        
        if not selected_providers:
            selected_providers = ['CPUExecutionProvider']
        
        return selected_providers
    
    def predict(
        self,
        X: np.ndarray,
        return_raw: bool = False
    ) -> np.ndarray:
        """
        Run inference on input data.
        
        Args:
            X: Input features (shape: [batch_size, n_features])
            return_raw: If True, return raw logits. If False, return probabilities.
            
        Returns:
            Predictions (probabilities or logits)
        """
        try:
            # Ensure correct shape
            if X.ndim == 1:
                X = X.reshape(1, -1)
            
            # Ensure float32
            X = X.astype(np.float32)
            
            # Run inference
            outputs = self.session.run(
                self.output_names,
                {self.input_names[0]: X}
            )
            
            # First output is usually the main prediction
            predictions = outputs[0]
            
            if not return_raw and predictions.shape[-1] > 1:
                # Apply softmax for multi-class classification
                predictions = self._softmax(predictions)
            
            return predictions
            
        except Exception as e:
            logger.error(f"ONNX inference failed: {e}")
            raise
    
    def predict_batch(
        self,
        X_list: List[np.ndarray],
        batch_size: int = 32
    ) -> np.ndarray:
        """
        Run batch inference with automatic batching.
        
        Args:
            X_list: List of input samples
            batch_size: Batch size for processing
            
        Returns:
            Concatenated predictions
        """
        predictions = []
        
        for i in range(0, len(X_list), batch_size):
            batch = X_list[i:i + batch_size]
            X_batch = np.array(batch, dtype=np.float32)
            
            batch_preds = self.predict(X_batch)
            predictions.append(batch_preds)
        
        return np.concatenate(predictions, axis=0)
    
    def predict_with_confidence(
        self,
        X: np.ndarray
    ) -> Tuple[np.ndarray, np.ndarray]:
        """
        Predict with confidence scores.
        
        Args:
            X: Input features
            
        Returns:
            Tuple of (predictions, confidence_scores)
        """
        probas = self.predict(X, return_raw=False)
        
        # Get predicted class
        predictions = np.argmax(probas, axis=1)
        
        # Get confidence (max probability)
        confidence = np.max(probas, axis=1)
        
        return predictions, confidence
    
    def benchmark(
        self,
        input_shape: Tuple[int, ...],
        num_iterations: int = 100
    ) -> Dict[str, float]:
        """
        Benchmark inference performance.
        
        Args:
            input_shape: Input tensor shape (e.g., (1, 10))
            num_iterations: Number of iterations for benchmarking
            
        Returns:
            Dict with performance metrics
        """
        import time
        
        # Generate random input
        X = np.random.randn(*input_shape).astype(np.float32)
        
        # Warmup
        for _ in range(10):
            self.predict(X)
        
        # Benchmark
        start = time.time()
        for _ in range(num_iterations):
            self.predict(X)
        end = time.time()
        
        elapsed = end - start
        avg_time = elapsed / num_iterations
        throughput = num_iterations / elapsed
        
        return {
            "total_time_sec": elapsed,
            "avg_time_ms": avg_time * 1000,
            "throughput_infer_per_sec": throughput,
            "input_shape": input_shape,
            "num_iterations": num_iterations
        }
    
    def _softmax(self, x: np.ndarray) -> np.ndarray:
        """Apply softmax to logits."""
        exp_x = np.exp(x - np.max(x, axis=-1, keepdims=True))
        return exp_x / np.sum(exp_x, axis=-1, keepdims=True)
    
    def get_model_info(self) -> Dict[str, Any]:
        """Get model metadata and info."""
        return {
            "model_path": str(self.model_path),
            "providers": self.providers,
            "inputs": [
                {
                    "name": inp.name,
                    "shape": inp.shape,
                    "type": inp.type
                }
                for inp in self.session.get_inputs()
            ],
            "outputs": [
                {
                    "name": out.name,
                    "shape": out.shape,
                    "type": out.type
                }
                for out in self.session.get_outputs()
            ],
            "opset_version": self.session.get_modelmeta().custom_metadata_map.get('ai.onnx.version', 'unknown')
        }


# Global ONNX engine instance
_global_onnx_engine: Optional[ONNXInferenceEngine] = None


def get_onnx_engine(
    onnx_model_path: Optional[str] = None,
    force_reload: bool = False
) -> ONNXInferenceEngine:
    """
    Get or create global ONNX inference engine.
    
    Args:
        onnx_model_path: Path to ONNX model (None = use default)
        force_reload: Force reload even if engine exists
        
    Returns:
        ONNXInferenceEngine instance
    """
    global _global_onnx_engine
    
    if _global_onnx_engine is None or force_reload:
        if onnx_model_path is None:
            # Try to find ONNX model in standard locations
            from src.config import config
            models_dir = Path(config.MODEL_DIR)
            
            possible_paths = [
                models_dir / "standard_model.onnx",
                models_dir / "ml_model.onnx",
                models_dir / "multitask_model.onnx",
            ]
            
            for path in possible_paths:
                if path.exists():
                    onnx_model_path = str(path)
                    break
            
            if onnx_model_path is None:
                raise FileNotFoundError(
                    f"No ONNX model found in {models_dir}. "
                    "Please export your PyTorch model to ONNX first."
                )
        
        _global_onnx_engine = ONNXInferenceEngine(onnx_model_path)
        logger.info(f"Global ONNX engine initialized: {onnx_model_path}")
    
    return _global_onnx_engine


def is_onnx_available() -> bool:
    """Check if ONNX model is available."""
    try:
        get_onnx_engine()
        return True
    except (FileNotFoundError, Exception):
        return False
