"""
Standard AI Client for communicating with FastAPI inference service
"""

import requests
import os
import time
from typing import Dict, Any, Optional
from datetime import datetime
import logging

# Configuration
STANDARD_AI_URL = os.getenv('STANDARD_AI_URL', 'http://localhost:8000')
TIMEOUT = int(os.getenv('STANDARD_AI_TIMEOUT', '30'))
ENABLED = os.getenv('STANDARD_AI_ENABLED', 'true').lower() == 'true'
FALLBACK_ENABLED = os.getenv('STANDARD_AI_FALLBACK', 'true').lower() == 'true'

# Setup logging
logger = logging.getLogger(__name__)

def check_service_health() -> bool:
    """
    Check if Standard AI service is available and healthy
    Returns: True if service is healthy, False otherwise
    """
    if not ENABLED:
        logger.debug("Standard AI is disabled via configuration")
        return False
    
    try:
        response = requests.get(
            f"{STANDARD_AI_URL}/health",
            timeout=5
        )
        if response.status_code == 200:
            data = response.json()
            return data.get('status') == 'healthy' and data.get('model_loaded', False)
        else:
            logger.warning(f"Standard AI health check failed: {response.status_code}")
            return False
    except requests.exceptions.RequestException as e:
        logger.warning(f"Standard AI service unavailable: {e}")
        return False
    except Exception as e:
        logger.error(f"Unexpected error checking Standard AI health: {e}")
        return False

def get_service_info() -> Optional[Dict[str, Any]]:
    """
    Get detailed information about Standard AI service
    Returns: Service info dict or None if unavailable
    """
    try:
        response = requests.get(
            f"{STANDARD_AI_URL}/model_info",
            timeout=5
        )
        if response.status_code == 200:
            return response.json()
        else:
            logger.warning(f"Failed to get service info: {response.status_code}")
            return None
    except Exception as e:
        logger.error(f"Error getting service info: {e}")
        return None

def _fallback_to_old_model(features: Dict[str, Any]) -> Dict[str, Any]:
    """
    Fallback to old ML models when Standard AI is unavailable
    Returns: Prediction result from old models
    """
    logger.info("Using fallback to old ML models")
    
    try:
        # Try multitask model first
        from src.ml.multitask_model import predict_multitask
        prediction = predict_multitask(features)
        return {
            'prediction': prediction,
            'model_used': 'fallback_multitask',
            'error': None
        }
    except Exception as e:
        logger.warning(f"Multitask model failed: {e}")
        
        try:
            # Fallback to basic auth model
            from src.ml.ml_model import predict_from_features_dict
            prediction = predict_from_features_dict(features)
            return {
                'prediction': prediction,
                'model_used': 'fallback_auth',
                'error': None
            }
        except Exception as e2:
            logger.error(f"All fallback models failed: {e2}")
            return {
                'prediction': None,
                'model_used': 'fallback_failed',
                'error': f"All models failed: {e}, {e2}"
            }

def predict_with_standard_ai(features: Dict[str, Any]) -> Dict[str, Any]:
    """
    Predict using Standard AI system with automatic fallback
    
    Args:
        features: Dictionary of features for prediction
        
    Returns:
        Dict with keys:
        - prediction: The prediction result
        - model_used: 'standard', 'fallback_multitask', 'fallback_auth', or 'fallback_failed'
        - error: Error message if any
    """
    if not ENABLED:
        logger.info("Standard AI disabled, using fallback")
        return _fallback_to_old_model(features)
    
    # Check service health first
    if not check_service_health():
        logger.warning("Standard AI service not healthy, using fallback")
        if FALLBACK_ENABLED:
            return _fallback_to_old_model(features)
        else:
            return {
                'prediction': None,
                'model_used': 'service_unavailable',
                'error': 'Standard AI service unavailable and fallback disabled'
            }
    
    # Try Standard AI prediction
    try:
        start_time = time.time()
        
        response = requests.post(
            f"{STANDARD_AI_URL}/predict",
            json={'features': features},
            timeout=TIMEOUT
        )
        
        processing_time = time.time() - start_time
        
        if response.status_code == 200:
            data = response.json()
            logger.info(f"Standard AI prediction successful in {processing_time:.3f}s")
            
            return {
                'prediction': data.get('prediction', {}),
                'model_used': 'standard',
                'error': None,
                'processing_time': processing_time,
                'confidence': data.get('confidence', 0.0)
            }
        else:
            logger.warning(f"Standard AI prediction failed: {response.status_code}")
            if FALLBACK_ENABLED:
                return _fallback_to_old_model(features)
            else:
                return {
                    'prediction': None,
                    'model_used': 'standard_failed',
                    'error': f"Standard AI returned {response.status_code}"
                }
                
    except requests.exceptions.Timeout:
        logger.warning(f"Standard AI request timeout after {TIMEOUT}s")
        if FALLBACK_ENABLED:
            return _fallback_to_old_model(features)
        else:
            return {
                'prediction': None,
                'model_used': 'timeout',
                'error': f"Request timeout after {TIMEOUT}s"
            }
            
    except requests.exceptions.RequestException as e:
        logger.warning(f"Standard AI request failed: {e}")
        if FALLBACK_ENABLED:
            return _fallback_to_old_model(features)
        else:
            return {
                'prediction': None,
                'model_used': 'request_failed',
                'error': str(e)
            }
            
    except Exception as e:
        logger.error(f"Unexpected error in Standard AI prediction: {e}")
        if FALLBACK_ENABLED:
            return _fallback_to_old_model(features)
        else:
            return {
                'prediction': None,
                'model_used': 'unexpected_error',
                'error': str(e)
            }

def predict_batch_with_standard_ai(features_list: list) -> Dict[str, Any]:
    """
    Batch prediction using Standard AI system
    
    Args:
        features_list: List of feature dictionaries
        
    Returns:
        Dict with batch prediction results
    """
    if not ENABLED or not check_service_health():
        logger.warning("Standard AI not available for batch prediction")
        return {
            'predictions': [],
            'model_used': 'fallback',
            'error': 'Standard AI service unavailable'
        }
    
    try:
        start_time = time.time()
        
        response = requests.post(
            f"{STANDARD_AI_URL}/predict_batch",
            json=features_list,
            timeout=TIMEOUT * 2  # Longer timeout for batch
        )
        
        processing_time = time.time() - start_time
        
        if response.status_code == 200:
            data = response.json()
            logger.info(f"Standard AI batch prediction successful: {data.get('count', 0)} items in {processing_time:.3f}s")
            
            return {
                'predictions': data.get('predictions', []),
                'model_used': 'standard',
                'error': None,
                'processing_time': processing_time,
                'count': data.get('count', 0)
            }
        else:
            logger.warning(f"Standard AI batch prediction failed: {response.status_code}")
            return {
                'predictions': [],
                'model_used': 'standard_failed',
                'error': f"Batch prediction failed: {response.status_code}"
            }
            
    except Exception as e:
        logger.error(f"Standard AI batch prediction error: {e}")
        return {
            'predictions': [],
            'model_used': 'batch_failed',
            'error': str(e)
        }

def get_standard_ai_status() -> Dict[str, Any]:
    """
    Get comprehensive status of Standard AI integration
    
    Returns:
        Dict with status information
    """
    is_healthy = check_service_health()
    service_info = get_service_info() if is_healthy else None
    
    return {
        'enabled': ENABLED,
        'fallback_enabled': FALLBACK_ENABLED,
        'service_healthy': is_healthy,
        'service_url': STANDARD_AI_URL,
        'timeout': TIMEOUT,
        'service_info': service_info,
        'timestamp': datetime.now().isoformat()
    }
