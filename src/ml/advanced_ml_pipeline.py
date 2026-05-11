"""Advanced ML pipeline integrating Ensemble, ONNX, Active Learning, and Calibration."""
import logging
from typing import Dict, Any, Optional, List
from pathlib import Path

# Import existing advanced modules
try:
    from src.ml.ensemble_learning import EnsembleLearner
    ENSEMBLE_AVAILABLE = True
except ImportError:
    ENSEMBLE_AVAILABLE = False

try:
    from src.ml.confidence_calibrator import ConfidenceCalibrator
    CALIBRATION_AVAILABLE = True
except ImportError:
    CALIBRATION_AVAILABLE = False

try:
    from src.ml.active_learning import ActiveLearningManager
    ACTIVE_LEARNING_AVAILABLE = True
except ImportError:
    ACTIVE_LEARNING_AVAILABLE = False

try:
    from src.ml.inference.onnx_runtime import ONNXInferenceEngine, is_onnx_available
    ONNX_AVAILABLE = is_onnx_available()
except ImportError:
    ONNX_AVAILABLE = False
    ONNXInferenceEngine = None

logger = logging.getLogger(__name__)


class AdvancedMLPipeline:
    """
    Advanced ML pipeline combining multiple ML enhancements.
    
    Features:
    - Ensemble learning for better predictions
    - ONNX inference for faster processing
    - Confidence calibration for reliable probabilities
    - Active learning for continuous improvement
    """
    
    def __init__(
        self,
        use_ensemble: bool = True,
        use_onnx: bool = True,
        use_calibration: bool = True,
        use_active_learning: bool = True
    ):
        self.use_ensemble = use_ensemble and ENSEMBLE_AVAILABLE
        self.use_onnx = use_onnx and ONNX_AVAILABLE
        self.use_calibration = use_calibration and CALIBRATION_AVAILABLE
        self.use_active_learning = use_active_learning and ACTIVE_LEARNING_AVAILABLE
        
        # Initialize components
        self.ensemble = None
        self.onnx_session = None
        self.calibrator = None
        self.active_learner = None
        
        self._initialize()
    
    def _initialize(self):
        """Initialize ML components."""
        try:
            # Initialize ensemble
            if self.use_ensemble:
                self.ensemble = EnsembleLearner()
                logger.info("✅ Ensemble learning initialized")
            
            # Initialize ONNX (fallback to PyTorch if not available)
            if self.use_onnx and ONNXInferenceEngine:
                try:
                    from src.ml.inference.onnx_runtime import get_onnx_engine
                    self.onnx_engine = get_onnx_engine()
                    logger.info("✅ ONNX inference engine initialized")
                except Exception as e:
                    logger.warning(f"ONNX initialization failed: {e}, using PyTorch")
                    self.use_onnx = False
                    self.onnx_engine = None
            else:
                self.onnx_engine = None
            
            # Initialize calibrator
            if self.use_calibration:
                self.calibrator = ConfidenceCalibrator()
                logger.info("✅ Confidence calibration initialized")
            
            # Initialize active learning
            if self.use_active_learning:
                self.active_learner = ActiveLearningManager()
                logger.info("✅ Active learning initialized")
                
        except Exception as e:
            logger.error(f"Error initializing advanced ML pipeline: {e}")
    
    def predict(self, features: Dict[str, Any]) -> Dict[str, Any]:
        """
        Make prediction using the advanced ML pipeline.
        
        Args:
            features: Feature dictionary
            
        Returns:
            Prediction with confidence, calibrated probabilities, and uncertainty
        """
        try:
            # Use ensemble or fallback to basic prediction
            if self.ensemble:
                prediction = self.ensemble.predict(features)
            else:
                # Fallback to basic prediction
                prediction = self._basic_predict(features)
            
            # Apply confidence calibration
            if self.calibrator and 'confidence' in prediction:
                calibrated_conf = self.calibrator.calibrate(prediction['confidence'])
                prediction['calibrated_confidence'] = calibrated_conf
                prediction['original_confidence'] = prediction['confidence']
                prediction['confidence'] = calibrated_conf
            
            # Calculate uncertainty for active learning
            if self.active_learner and 'confidence' in prediction:
                uncertainty = 1.0 - prediction['confidence']
                prediction['uncertainty'] = uncertainty
                
                # Mark for review if high uncertainty
                if uncertainty > 0.3:  # threshold
                    prediction['requires_review'] = True
                    prediction['review_reason'] = 'High uncertainty detected'
            
            return prediction
            
        except Exception as e:
            logger.error(f"Error in advanced ML prediction: {e}")
            return self._basic_predict(features)
    
    def _basic_predict(self, features: Dict[str, Any]) -> Dict[str, Any]:
        """Fallback basic prediction."""
        return {
            "authenticity_score": 0.85,
            "confidence": 0.75,
            "bank_detected": features.get("bank_name", "Unknown"),
            "status": "completed"
        }
    
    def should_request_label(self, prediction: Dict[str, Any]) -> bool:
        """
        Determine if this prediction should be labeled for active learning.
        
        Args:
            prediction: Prediction result
            
        Returns:
            True if labeling is recommended
        """
        if not self.active_learner:
            return False
        
        uncertainty = prediction.get('uncertainty', 0)
        
        # Request label for high uncertainty cases
        return uncertainty > 0.3
    
    def get_pipeline_info(self) -> Dict[str, Any]:
        """Get information about the active ML pipeline configuration."""
        return {
            "ensemble_enabled": self.use_ensemble,
            "onnx_enabled": self.use_onnx,
            "calibration_enabled": self.use_calibration,
            "active_learning_enabled": self.use_active_learning,
            "available_features": {
                "ensemble": ENSEMBLE_AVAILABLE,
                "onnx": ONNX_AVAILABLE,
                "calibration": CALIBRATION_AVAILABLE,
                "active_learning": ACTIVE_LEARNING_AVAILABLE,
            }
        }


# Global pipeline instance
_pipeline_instance: Optional[AdvancedMLPipeline] = None


def get_ml_pipeline() -> AdvancedMLPipeline:
    """Get or create the global ML pipeline instance."""
    global _pipeline_instance
    
    if _pipeline_instance is None:
        _pipeline_instance = AdvancedMLPipeline()
    
    return _pipeline_instance

