"""
Celery tasks for ML processing
"""

import logging
import time
from typing import Dict, Any, Optional
from celery import current_task

from src.celery_app import task
from src.ml.enhanced_ai_analyzer import EnhancedAIAnalyzer
from src.ml.fallback_system import fallback_system
from src.utils.redis_client import get_redis_client

# Optional import for ensemble learning
try:
    from src.ml.ensemble_learning import EnsembleLearningSystem
    ENSEMBLE_AVAILABLE = True
except (ImportError, AttributeError):
    ENSEMBLE_AVAILABLE = False
    EnsembleLearningSystem = None

logger = logging.getLogger(__name__)


@task(bind=True, max_retries=3, default_retry_delay=60)
def predict_authenticity_async(self, features: Dict[str, Any], user_id: int) -> Dict[str, Any]:
    """
    Асинхронное предсказание подлинности чека
    
    Args:
        features: Признаки для анализа
        user_id: ID пользователя
        
    Returns:
        Dict с результатами предсказания
    """
    try:
        logger.info(f"Starting ML prediction for user {user_id}")
        
        # Update task status
        self.update_state(
            state='PROGRESS',
            meta={'stage': 'loading_model', 'progress': 20, 'message': 'Загружаю модель ИИ...'}
        )
        
        # Try ensemble prediction first
        model_used = None
        result = None
        
        if ENSEMBLE_AVAILABLE and EnsembleLearningSystem:
            try:
                ensemble = EnsembleLearningSystem()
                ensemble_result = ensemble.predict_ensemble(features)
                # Extract authenticity and probability from ensemble result
                if isinstance(ensemble_result, dict):
                    ensemble_pred = ensemble_result.get('ensemble', {})
                    authenticity = ensemble_pred.get('authenticity', 'Unknown')
                    probability = ensemble_pred.get('confidence', 0.5)
                    result = {
                        'authenticity': authenticity,
                        'probability': probability,
                        'confidence': probability
                    }
                model_used = 'ensemble'
                logger.info("Ensemble prediction completed")
                
            except Exception as e:
                logger.warning(f"Ensemble prediction failed: {e}, trying enhanced model")
                model_used = None  # Reset to try next model
        
        # If ensemble not available or failed, try enhanced model
        if model_used != 'ensemble':
            
            # Update progress
            self.update_state(
                state='PROGRESS',
                meta={'stage': 'fallback_model', 'progress': 40, 'message': 'Использую резервную модель...'}
            )
            
            try:
                # EnhancedAIAnalyzer requires a file path, not just features
                # For async prediction with features only, use fallback system
                # Enhanced model is typically used in analyze_check() which requires file path
                logger.info("Enhanced model requires file path, using fallback system")
                raise NotImplementedError("EnhancedAIAnalyzer requires file path")
                
            except Exception as e2:
                logger.warning(f"Enhanced model not applicable: {e2}, using fallback")
                
                # Update progress
                self.update_state(
                    state='PROGRESS',
                    meta={'stage': 'fallback_rules', 'progress': 60, 'message': 'Использую правила...'}
                )
                
                # Use fallback system
                def dummy_ml_predict(features_dict):
                    """Dummy ML prediction function for fallback"""
                    return {'authenticity': 'Unknown', 'probability': 0.5}
                
                fallback_result = fallback_system.predict_with_fallback(
                    features, 
                    dummy_ml_predict
                )
                result = {
                    'authenticity': fallback_result.get('authenticity', 'Unknown'),
                    'probability': fallback_result.get('probability', 0.5),
                    'confidence': fallback_result.get('probability', 0.5)
                }
                model_used = 'fallback'
                logger.info("Fallback prediction completed")
        
        # Update progress
        self.update_state(
            state='PROGRESS',
            meta={'stage': 'processing', 'progress': 80, 'message': 'Обрабатываю результат...'}
        )
        
        # Prepare result
        prediction_result = {
            'success': True,
            'user_id': user_id,
            'authenticity': result.get('authenticity', 'Unknown'),
            'probability': result.get('probability', 0.5),
            'confidence': result.get('confidence', 0.5),
            'model_used': model_used,
            'features_analyzed': len(features),
            'processing_time': time.time(),
            'task_id': self.request.id,
            'raw_result': result
        }
        
        # Update final progress
        self.update_state(
            state='PROGRESS',
            meta={'stage': 'completed', 'progress': 100, 'message': 'Анализ завершен'}
        )
        
        # Cache result in Redis
        try:
            redis_client = get_redis_client()
            if redis_client.is_healthy():
                cache_key = f"ml_prediction:{user_id}:{hash(str(features))}"
                redis_client.set(cache_key, prediction_result, ttl=3600)  # 1 hour TTL
        except Exception as e:
            logger.warning(f"Failed to cache ML result: {e}")
        
        logger.info(f"ML prediction completed for user {user_id}")
        return prediction_result
        
    except Exception as e:
        logger.error(f"ML prediction failed for user {user_id}: {e}")
        
        # Update error state
        self.update_state(
            state='FAILURE',
            meta={
                'error': str(e),
                'user_id': user_id,
                'features_count': len(features) if features else 0
            }
        )
        
        # Retry if possible
        if self.request.retries < self.max_retries:
            logger.info(f"Retrying ML prediction (attempt {self.request.retries + 1})")
            raise self.retry(countdown=60)
        
        raise


@task(bind=True, max_retries=2, default_retry_delay=30)
def retrain_model_async(self, training_data: Dict[str, Any]) -> Dict[str, Any]:
    """
    Асинхронное переобучение модели
    
    Args:
        training_data: Данные для обучения
        
    Returns:
        Dict с результатами переобучения
    """
    try:
        logger.info("Starting model retraining")
        
        # Update task status
        self.update_state(
            state='PROGRESS',
            meta={'stage': 'preparing', 'progress': 10, 'message': 'Подготавливаю данные...'}
        )
        
        # Prepare training data
        from src.ml.adaptive_learning import prepare_training_data
        prepared_data = prepare_training_data(training_data)
        
        # Update progress
        self.update_state(
            state='PROGRESS',
            meta={'stage': 'training', 'progress': 30, 'message': 'Обучаю модель...'}
        )
        
        # Train model
        from src.ml.adaptive_learning import train_model
        training_result = train_model(prepared_data)
        
        # Update progress
        self.update_state(
            state='PROGRESS',
            meta={'stage': 'validating', 'progress': 70, 'message': 'Проверяю качество...'}
        )
        
        # Validate model
        validation_score = training_result.get('validation_score', 0.0)
        
        # Update progress
        self.update_state(
            state='PROGRESS',
            meta={'stage': 'saving', 'progress': 90, 'message': 'Сохраняю модель...'}
        )
        
        # Save model
        model_path = training_result.get('model_path')
        if model_path:
            logger.info(f"Model saved to: {model_path}")
        
        # Update final progress
        self.update_state(
            state='PROGRESS',
            meta={'stage': 'completed', 'progress': 100, 'message': 'Переобучение завершено'}
        )
        
        result = {
            'success': True,
            'validation_score': validation_score,
            'model_path': model_path,
            'training_samples': len(prepared_data),
            'processing_time': time.time(),
            'task_id': self.request.id
        }
        
        logger.info("Model retraining completed successfully")
        return result
        
    except Exception as e:
        logger.error(f"Model retraining failed: {e}")
        
        # Update error state
        self.update_state(
            state='FAILURE',
            meta={
                'error': str(e),
                'training_samples': len(training_data) if training_data else 0
            }
        )
        
        # Retry if possible
        if self.request.retries < self.max_retries:
            logger.info(f"Retrying model retraining (attempt {self.request.retries + 1})")
            raise self.retry(countdown=30)
        
        raise


@task(bind=True)
def batch_predict_authenticity(self, features_list: list, user_id: int) -> list:
    """
    Пакетное предсказание подлинности для нескольких чеков
    
    Args:
        features_list: Список признаков для анализа
        user_id: ID пользователя
        
    Returns:
        List с результатами предсказаний
    """
    try:
        logger.info(f"Starting batch prediction for {len(features_list)} items")
        
        results = []
        total_items = len(features_list)
        
        for i, features in enumerate(features_list):
            # Update progress
            progress = int((i / total_items) * 100)
            self.update_state(
                state='PROGRESS',
                meta={
                    'stage': 'processing',
                    'progress': progress,
                    'message': f'Обрабатываю {i+1} из {total_items}...'
                }
            )
            
            # Predict for single item
            try:
                result = predict_authenticity_async.delay(features, user_id).get()
                results.append(result)
            except Exception as e:
                logger.warning(f"Failed to predict item {i}: {e}")
                results.append({
                    'success': False,
                    'error': str(e),
                    'index': i
                })
        
        # Update final progress
        self.update_state(
            state='PROGRESS',
            meta={'stage': 'completed', 'progress': 100, 'message': 'Пакетная обработка завершена'}
        )
        
        logger.info(f"Batch prediction completed: {len(results)} results")
        return results
        
    except Exception as e:
        logger.error(f"Batch prediction failed: {e}")
        raise


@task(bind=True)
def update_model_cache(self, model_type: str) -> bool:
    """
    Обновление кэша модели
    
    Args:
        model_type: Тип модели для обновления
        
    Returns:
        bool: True если кэш обновлен
    """
    try:
        logger.info(f"Updating cache for model type: {model_type}")
        
        # Clear existing cache
        redis_client = get_redis_client()
        if redis_client.is_healthy():
            pattern = f"ml_model:{model_type}:*"
            keys = redis_client.keys(pattern)
            for key in keys:
                redis_client.delete(key)
            logger.info(f"Cleared {len(keys)} cache entries for {model_type}")
        
        # Reload model
        if model_type == 'ensemble' and ENSEMBLE_AVAILABLE and EnsembleLearningSystem:
            predictor = EnsembleLearningSystem()
            # EnsembleLearningSystem doesn't have load_models, weights are loaded in __init__
            logger.info("Ensemble model reloaded")
        elif model_type == 'enhanced':
            from src.ml.enhanced_ai_analyzer import EnhancedAIAnalyzer
            analyzer = EnhancedAIAnalyzer()
            analyzer.load_model()
        
        logger.info(f"Model cache updated for {model_type}")
        return True
        
    except Exception as e:
        logger.error(f"Failed to update model cache for {model_type}: {e}")
        return False
