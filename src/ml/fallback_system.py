"""
ML Fallback System for robust predictions
Provides rule-based fallback when ML models fail
"""

import logging
from typing import Dict, Any, Optional
from datetime import datetime

logger = logging.getLogger(__name__)

class MLFallbackSystem:
    """Fallback system for ML predictions"""
    
    def __init__(self):
        self.fallback_count = 0
        self.total_predictions = 0
        self.fallback_threshold = 0.1  # Alert if >10% fallback rate
        
    def rule_based_prediction(self, features: Dict[str, Any]) -> Dict[str, Any]:
        """
        Rule-based prediction as fallback
        
        Args:
            features: Feature dictionary from PDF analysis
            
        Returns:
            Prediction result with confidence
        """
        try:
            # Extract key features
            template_score = features.get('template_score', 0.0)
            has_producer = features.get('has_producer', 0)
            mod_after_create = features.get('mod_after_create', 0)
            has_issuer = features.get('has_issuer', 0)
            has_amount = features.get('has_amount', 0)
            has_datetime = features.get('has_datetime', 0)
            
            # Rule-based scoring
            score = 0.0
            confidence = 0.5  # Lower confidence for rule-based
            
            # Template score is primary indicator
            if template_score > 0.8:
                score += 0.4
            elif template_score > 0.6:
                score += 0.2
            elif template_score < 0.3:
                score -= 0.3
            
            # Producer validation
            if has_producer == 1:
                score += 0.2
            else:
                score -= 0.1
                
            # Modification check
            if mod_after_create == 0:
                score += 0.1
            else:
                score -= 0.2
                
            # Required fields
            if has_issuer == 1:
                score += 0.1
            if has_amount == 1:
                score += 0.1
            if has_datetime == 1:
                score += 0.1
            
            # Determine authenticity
            if score >= 0.5:
                authenticity = "Original"
                probability = min(0.9, 0.5 + score * 0.4)
            elif score >= 0.2:
                authenticity = "Suspicious"
                probability = 0.3 + score * 0.4
            else:
                authenticity = "Fake"
                probability = max(0.1, 0.5 - score * 0.4)
            
            return {
                'authenticity': authenticity,
                'probability': probability,
                'confidence': confidence,
                'method': 'rule_based',
                'score': score,
                'features_used': {
                    'template_score': template_score,
                    'has_producer': has_producer,
                    'mod_after_create': mod_after_create,
                    'has_issuer': has_issuer,
                    'has_amount': has_amount,
                    'has_datetime': has_datetime
                }
            }
            
        except Exception as e:
            logger.error(f"Rule-based prediction failed: {e}")
            return {
                'authenticity': 'Unknown',
                'probability': 0.5,
                'confidence': 0.1,
                'method': 'rule_based_error',
                'error': str(e)
            }
    
    def predict_with_fallback(self, features: Dict[str, Any], 
                            ml_predict_func: callable) -> Dict[str, Any]:
        """
        Predict with ML model and fallback to rule-based if needed
        
        Args:
            features: Feature dictionary
            ml_predict_func: ML prediction function
            
        Returns:
            Prediction result
        """
        self.total_predictions += 1
        
        try:
            # Try ML prediction first
            ml_result = ml_predict_func(features)
            
            # Validate ML result
            if self._validate_ml_result(ml_result):
                return ml_result
            else:
                logger.warning("ML prediction validation failed, using fallback")
                return self._use_fallback(features)
                
        except Exception as e:
            logger.error(f"ML prediction failed: {e}")
            return self._use_fallback(features)
    
    def _validate_ml_result(self, result: Dict[str, Any]) -> bool:
        """Validate ML prediction result"""
        try:
            # Check required fields
            if 'authenticity' not in result:
                return False
            if 'probability' not in result:
                return False
                
            # Check authenticity values
            valid_authenticity = ['Original', 'Fake', 'Suspicious', 'Unknown']
            if result['authenticity'] not in valid_authenticity:
                return False
                
            # Check probability range
            prob = result['probability']
            if not isinstance(prob, (int, float)) or prob < 0 or prob > 1:
                return False
                
            return True
            
        except Exception:
            return False
    
    def _use_fallback(self, features: Dict[str, Any]) -> Dict[str, Any]:
        """Use rule-based fallback"""
        self.fallback_count += 1
        result = self.rule_based_prediction(features)
        result['fallback_used'] = True
        
        # Check if we need to alert admin
        if self._should_alert_admin():
            self._alert_admin()
            
        return result
    
    def _should_alert_admin(self) -> bool:
        """Check if fallback rate is too high"""
        if self.total_predictions < 10:  # Need minimum samples
            return False
            
        fallback_rate = self.fallback_count / self.total_predictions
        return fallback_rate > self.fallback_threshold
    
    def _alert_admin(self) -> None:
        """Alert admin about high fallback rate"""
        fallback_rate = self.fallback_count / self.total_predictions
        logger.warning(
            f"High ML fallback rate: {fallback_rate:.2%} "
            f"({self.fallback_count}/{self.total_predictions})"
        )
        
        # TODO: Send notification to admin
        # This could be integrated with the notification system
    
    def get_fallback_stats(self) -> Dict[str, Any]:
        """Get fallback statistics"""
        if self.total_predictions == 0:
            return {
                'total_predictions': 0,
                'fallback_count': 0,
                'fallback_rate': 0.0,
                'status': 'no_data'
            }
            
        fallback_rate = self.fallback_count / self.total_predictions
        
        return {
            'total_predictions': self.total_predictions,
            'fallback_count': self.fallback_count,
            'fallback_rate': fallback_rate,
            'status': 'high_fallback' if fallback_rate > self.fallback_threshold else 'normal'
        }

# Global fallback system instance
fallback_system = MLFallbackSystem()
