"""
Ensemble Learning System for PDF Check Authentication

This module integrates multiple models (visual, textual, ML, rule-based)
and uses dynamic weighting for improved predictions.
"""

import json
import logging
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

from src.config import ENABLE_ENSEMBLE, UPDATE_WEIGHTS_INTERVAL, DB_TYPE
from src.db import (
    get_model_weights,
    get_recent_performance_metrics,
    log_prediction,
    update_model_weights,
    get_conn,
)

logger = logging.getLogger(__name__)


class EnsembleLearningSystem:
    """Ensemble learning system that combines multiple prediction models"""

    def __init__(self):
        self.enabled = ENABLE_ENSEMBLE
        self.update_interval = UPDATE_WEIGHTS_INTERVAL
        self.prediction_count = 0

        # Initialize default weights
        self.default_weights = {
            "visual": 0.3,
            "textual": 0.25,
            "ml": 0.3,
            "rules": 0.15,
        }

        # Load current weights from database
        self.weights = self._load_weights()

        logger.info(f"Ensemble Learning System initialized. Enabled: {self.enabled}")
        logger.info(f"Current weights: {self.weights}")
        
        # Валидация весов при инициализации
        self._validate_weights()

    def _load_weights(self) -> Dict[str, float]:
        """Load model weights from database"""
        try:
            db_weights = get_model_weights()
            if db_weights:
                # Normalize weights to sum to 1
                total = sum(db_weights.values())
                if total > 0:
                    return {k: v / total for k, v in db_weights.items()}

            # Return default weights if none found
            return self.default_weights.copy()

        except Exception as e:
            logger.error(f"Error loading weights: {e}")
            return self.default_weights.copy()

    def _validate_weights(self, weights: Optional[Dict[str, float]] = None) -> bool:
        """
        Валидирует веса (сумма должна быть ≈ 1.0)
        
        Args:
            weights: Веса для валидации (если None, использует self.weights)
        
        Returns:
            True если веса валидны, False иначе
        """
        if weights is None:
            weights = self.weights
        
        total = sum(weights.values())
        tolerance = 0.01  # Допустимое отклонение
        
        if abs(total - 1.0) > tolerance:
            logger.warning(f"Weights sum to {total:.4f}, expected 1.0. Normalizing...")
            # Нормализуем веса
            if total > 0:
                weights = {k: v / total for k, v in weights.items()}
                if weights is self.weights:
                    self.weights = weights
            return False
        
        return True
    
    def _save_weights(self, weights: Dict[str, float]):
        """Save model weights to database"""
        try:
            # Валидируем перед сохранением
            if not self._validate_weights(weights):
                # Нормализуем если нужно
                total = sum(weights.values())
                if total > 0:
                    weights = {k: v / total for k, v in weights.items()}
            
            update_model_weights(weights)
            logger.info(f"Updated model weights: {weights}")
        except Exception as e:
            logger.error(f"Error saving weights: {e}")

    def predict_ensemble(
        self, features: Dict[str, Any], pdf_path: str = None
    ) -> Dict[str, Any]:
        """
        Make ensemble prediction using all available models

        Args:
            features: Extracted features from PDF
            pdf_path: Path to PDF file for visual analysis

        Returns:
            Dict with ensemble prediction and individual model predictions
        """
        if not self.enabled:
            # Fallback to single model prediction
            return self._single_model_prediction(features)

        try:
            # Get predictions from all models
            predictions = {}
            confidences = {}

            # Visual model prediction
            visual_pred = self._predict_visual(features, pdf_path)
            if visual_pred:
                predictions["visual"] = visual_pred
                confidences["visual"] = visual_pred.get("confidence", 0.0)

            # Textual model prediction
            textual_pred = self._predict_textual(features)
            if textual_pred:
                predictions["textual"] = textual_pred
                confidences["textual"] = textual_pred.get("confidence", 0.0)

            # ML model prediction
            ml_pred = self._predict_ml(features)
            if ml_pred:
                predictions["ml"] = ml_pred
                confidences["ml"] = ml_pred.get("confidence", 0.0)

            # Rule-based prediction
            rules_pred = self._predict_rules(features)
            if rules_pred:
                predictions["rules"] = rules_pred
                confidences["rules"] = rules_pred.get("confidence", 0.0)

            if not predictions:
                logger.warning("No model predictions available")
                return self._default_prediction()

            # Combine predictions using weighted voting
            ensemble_result = self._weighted_vote(predictions, confidences)

            # Update prediction count and check for weight updates
            self.prediction_count += 1
            if self.prediction_count % self.update_interval == 0:
                self._update_weights()

            return {
                "ensemble": ensemble_result,
                "individual_predictions": predictions,
                "weights": self.weights.copy(),
                "prediction_count": self.prediction_count,
            }

        except Exception as e:
            logger.error(f"Error in ensemble prediction: {e}")
            return self._default_prediction()

    def _predict_visual(
        self, features: Dict[str, Any], pdf_path: str = None
    ) -> Optional[Dict]:
        """Get prediction from visual model"""
        try:
            if not pdf_path:
                return None

            from src.parsers.visual_bank_detector import VisualBankDetector

            detector = VisualBankDetector()
            bank, confidence, details = detector.detect_bank(pdf_path)

            return {
                "bank": bank,
                "confidence": confidence,
                "details": details,
                "model_type": "visual",
            }
        except Exception as e:
            logger.error(f"Error in visual prediction: {e}")
            return None

    def _predict_textual(self, features: Dict[str, Any]) -> Optional[Dict]:
        """Get prediction from textual analysis"""
        try:
            from src.parsers.advanced_parser import AdvancedCheckParser

            parser = AdvancedCheckParser()

            # Extract bank from text
            text = features.get("text", "")
            bank = parser._extract_bank(text)

            # Calculate confidence based on text quality
            confidence = 0.8 if bank and bank != "Неизвестно" else 0.2

            return {"bank": bank, "confidence": confidence, "model_type": "textual"}
        except Exception as e:
            logger.error(f"Error in textual prediction: {e}")
            return None

    def _predict_ml(self, features: Dict[str, Any]) -> Optional[Dict]:
        """Get prediction from ML model"""
        try:
            from src.ml.multitask_model import load_multitask_model, predict_multitask

            model, scaler, bank_encoder, status_encoder = load_multitask_model()
            if model is None:
                return None

            # Prepare features for ML model
            feature_vector = self._prepare_ml_features(features)
            if feature_vector is None:
                return None

            # Make prediction
            prediction = predict_multitask(feature_vector)

            return {
                "bank": prediction.get("bank"),
                "amount": prediction.get("amount"),
                "status": prediction.get("status"),
                "confidence": prediction.get("confidence", 0.0),
                "model_type": "ml",
            }
        except Exception as e:
            logger.error(f"Error in ML prediction: {e}")
            return None

    def _predict_rules(self, features: Dict[str, Any]) -> Optional[Dict]:
        """Get prediction from rule-based system"""
        try:
            # Simple rule-based predictions based on patterns
            text = features.get("text", "").lower()
            amount = features.get("amount", 0)

            # Bank detection rules
            bank = None
            confidence = 0.0

            if "сбербанк" in text or "sberbank" in text:
                bank = "Сбербанк"
                confidence = 0.9
            elif "втб" in text or "vtb" in text:
                bank = "ВТБ"
                confidence = 0.9
            elif "т-банк" in text or "tinkoff" in text:
                bank = "Т-Банк"
                confidence = 0.9
            elif "альфа" in text or "alfa" in text:
                bank = "Альфабанк"
                confidence = 0.9
            elif "псб" in text or "промсвязьбанк" in text:
                bank = "ПСБ"
                confidence = 0.9
            elif "райффайзен" in text or "raiffeisen" in text:
                bank = "Райффайзен"
                confidence = 0.9

            # Status detection rules
            status = None
            if any(word in text for word in ["успешно", "выполнен", "оплачено"]):
                status = "Успешно"
            elif any(word in text for word in ["отклонен", "ошибка", "недостаточно"]):
                status = "Неуспешно"
            else:
                status = "Неизвестно"

            return {
                "bank": bank,
                "amount": amount,
                "status": status,
                "confidence": confidence,
                "model_type": "rules",
            }
        except Exception as e:
            logger.error(f"Error in rules prediction: {e}")
            return None

    def _prepare_ml_features(self, features: Dict[str, Any]) -> Optional[np.ndarray]:
        """Prepare features for ML model"""
        try:
            # Extract numerical features
            feature_vector = []

            # Basic features
            feature_vector.append(features.get("text_length", 0))
            feature_vector.append(features.get("amount", 0))
            feature_vector.append(features.get("has_date", 0))
            feature_vector.append(features.get("has_time", 0))
            feature_vector.append(features.get("has_amount", 0))
            feature_vector.append(features.get("has_status", 0))

            # Bank presence features
            bank_features = [
                "has_sberbank",
                "has_vtb",
                "has_tbank",
                "has_alfa",
                "has_psb",
                "has_raiffeisen",
                "has_other_bank",
            ]
            for bank_feature in bank_features:
                feature_vector.append(features.get(bank_feature, 0))

            # Status features
            status_features = [
                "has_success_status",
                "has_failure_status",
                "has_unknown_status",
            ]
            for status_feature in status_features:
                feature_vector.append(features.get(status_feature, 0))

            # Pad or truncate to expected size (adjust based on your model)
            expected_size = 20  # Adjust based on your model's input size
            while len(feature_vector) < expected_size:
                feature_vector.append(0)
            feature_vector = feature_vector[:expected_size]

            return np.array(feature_vector, dtype=np.float32).reshape(1, -1)

        except Exception as e:
            logger.error(f"Error preparing ML features: {e}")
            return None

    def _weighted_vote(
        self, predictions: Dict[str, Dict], confidences: Dict[str, float]
    ) -> Dict[str, Any]:
        """Combine predictions using weighted voting"""
        try:
            # Weighted voting for bank prediction
            bank_votes = {}
            total_bank_weight = 0

            for model_name, pred in predictions.items():
                bank = pred.get("bank")
                if bank and bank != "Неизвестно":
                    weight = self.weights.get(model_name, 0.0) * confidences.get(
                        model_name, 0.0
                    )
                    bank_votes[bank] = bank_votes.get(bank, 0.0) + weight
                    total_bank_weight += weight

            # Select bank with highest weighted vote
            ensemble_bank = (
                max(bank_votes.items(), key=lambda x: x[1])[0]
                if bank_votes
                else "Неизвестно"
            )
            ensemble_bank_confidence = bank_votes.get(ensemble_bank, 0.0) / max(
                total_bank_weight, 0.001
            )

            # Weighted average for amount
            amount_sum = 0
            amount_weight = 0
            for model_name, pred in predictions.items():
                amount = pred.get("amount", 0)
                if amount and amount > 0:
                    weight = self.weights.get(model_name, 0.0) * confidences.get(
                        model_name, 0.0
                    )
                    amount_sum += amount * weight
                    amount_weight += weight

            ensemble_amount = (
                amount_sum / max(amount_weight, 0.001) if amount_weight > 0 else 0
            )

            # Weighted voting for status
            status_votes = {}
            total_status_weight = 0

            for model_name, pred in predictions.items():
                status = pred.get("status")
                if status:
                    weight = self.weights.get(model_name, 0.0) * confidences.get(
                        model_name, 0.0
                    )
                    status_votes[status] = status_votes.get(status, 0.0) + weight
                    total_status_weight += weight

            ensemble_status = (
                max(status_votes.items(), key=lambda x: x[1])[0]
                if status_votes
                else "Неизвестно"
            )
            ensemble_status_confidence = status_votes.get(ensemble_status, 0.0) / max(
                total_status_weight, 0.001
            )

            # Overall confidence
            overall_confidence = (
                ensemble_bank_confidence + ensemble_status_confidence
            ) / 2

            # Determine authenticity verdict based on confidence and bank detection
            if overall_confidence >= 0.7 and ensemble_bank != "Неизвестно":
                authenticity_verdict = "Оригинальный"
            elif overall_confidence >= 0.4:
                authenticity_verdict = "Подозрительный"
            else:
                authenticity_verdict = "Поддельный"

            return {
                "bank": ensemble_bank,
                "amount": ensemble_amount,
                "status": ensemble_status,
                "authenticity_verdict": authenticity_verdict,
                "confidence": overall_confidence,
                "bank_confidence": ensemble_bank_confidence,
                "status_confidence": ensemble_status_confidence,
                "model_type": "ensemble",
            }

        except Exception as e:
            logger.error(f"Error in weighted voting: {e}")
            return self._default_prediction()

    def _update_weights(self):
        """Update model weights based on recent performance"""
        try:
            # Get recent performance metrics
            recent_metrics = get_recent_performance_metrics(limit=50)

            if not recent_metrics:
                return

            # Calculate accuracy for each model type
            model_accuracies = {}
            for metric in recent_metrics:
                model_type = metric.get("model_type", "unknown")
                accuracy = metric.get("accuracy", 0.0)

                if model_type not in model_accuracies:
                    model_accuracies[model_type] = []
                model_accuracies[model_type].append(accuracy)

            # Calculate average accuracy for each model
            avg_accuracies = {}
            for model_type, accuracies in model_accuracies.items():
                if accuracies:
                    avg_accuracies[model_type] = np.mean(accuracies)

            # Update weights based on performance
            if avg_accuracies:
                # Правило обновления весов:
                # 1. Нормализуем accuracy каждого модели
                # 2. Используем как новые веса
                # 3. Сглаживаем обновление (70% старые, 30% новые) для стабильности
                
                total_accuracy = sum(avg_accuracies.values())
                if total_accuracy > 0:
                    new_weights = {}
                    for model_type, accuracy in avg_accuracies.items():
                        new_weights[model_type] = accuracy / total_accuracy

                    # Smooth the weight update (70% old, 30% new) для стабильности
                    for model_type in self.weights:
                        old_weight = self.weights[model_type]
                        new_weight = new_weights.get(model_type, old_weight)
                        self.weights[model_type] = 0.7 * old_weight + 0.3 * new_weight

                    # Normalize weights
                    total_weight = sum(self.weights.values())
                    if total_weight > 0:
                        self.weights = {
                            k: v / total_weight for k, v in self.weights.items()
                        }

                    # Save updated weights
                    self._save_weights(self.weights)

                    logger.info(
                        f"Updated model weights based on performance: {self.weights}"
                    )

        except Exception as e:
            logger.error(f"Error updating weights: {e}")

    def get_ensemble_strategy(self) -> Dict[str, Any]:
        """
        Возвращает описание текущей стратегии ансамбля
        
        Returns:
            Словарь с описанием стратегии
        """
        return {
            "enabled": self.enabled,
            "weights": self.weights.copy(),
            "signals": {
                "visual": {
                    "weight": self.weights.get("visual", 0.3),
                    "description": "Vision AI анализ (CNN + ViT)",
                    "priority": 1
                },
                "ml": {
                    "weight": self.weights.get("ml", 0.3),
                    "description": "ML модель (MultitaskNet)",
                    "priority": 2
                },
                "textual": {
                    "weight": self.weights.get("textual", 0.25),
                    "description": "Текстовый анализ (извлечение из текста)",
                    "priority": 3
                },
                "rules": {
                    "weight": self.weights.get("rules", 0.15),
                    "description": "Rule-based система (паттерны и правила)",
                    "priority": 4
                }
            },
            "fallback_hierarchy": ["visual", "ml", "textual", "rules"],
            "update_interval": self.update_interval,
            "update_method": "performance_based",
            "weight_update_rule": "Normalize accuracies from recent performance metrics, smooth with 70% old + 30% new"
        }
    
    def _single_model_prediction(self, features: Dict[str, Any]) -> Dict[str, Any]:
        """
        Fallback to single model prediction when ensemble is disabled
        
        Fallback hierarchy: visual → ml → textual → rules
        """
        try:
            # Fallback hierarchy: visual → ml → textual → rules
            fallback_order = ["visual", "ml", "textual", "rules"]
            
            for model_type in fallback_order:
                try:
                    if model_type == "visual":
                        # Visual требует pdf_path, пропускаем если нет
                        continue
                    elif model_type == "ml":
                        pred = self._predict_ml(features)
                    elif model_type == "textual":
                        pred = self._predict_textual(features)
                    elif model_type == "rules":
                        pred = self._predict_rules(features)
                    else:
                        continue
                    
                    if pred:
                        logger.info(f"Fallback to {model_type} model")
                        return {
                            "ensemble": pred,
                            "individual_predictions": {model_type: pred},
                            "weights": {model_type: 1.0},
                            "prediction_count": self.prediction_count,
                            "fallback_used": model_type
                        }
                except Exception as e:
                    logger.warning(f"Error in {model_type} fallback: {e}")
                    continue

            # Если все fallback'и не сработали
            logger.warning("All fallback models failed, using default prediction")
            return self._default_prediction()

        except Exception as e:
            logger.error(f"Error in single model prediction: {e}")
            return self._default_prediction()

    def _default_prediction(self) -> Dict[str, Any]:
        """Default prediction when all models fail"""
        return {
            "ensemble": {
                "bank": "Неизвестно",
                "amount": 0,
                "status": "Неизвестно",
                "authenticity_verdict": "Неизвестно",
                "confidence": 0.0,
                "model_type": "default",
            },
            "individual_predictions": {},
            "weights": self.weights.copy(),
            "prediction_count": self.prediction_count,
        }

    def get_status(self) -> Dict[str, Any]:
        """Get ensemble system status"""
        # Получаем реальное количество предсказаний из базы данных
        total_predictions = self.prediction_count
        try:
            conn = get_conn()
            cur = conn.cursor()
            
            # Считаем общее количество обработанных чеков (с предсказаниями)
            cur.execute("SELECT COUNT(*) FROM checks WHERE authenticity IS NOT NULL")
            
            result = cur.fetchone()
            if result:
                # Обрабатываем результат для обоих типов БД
                if isinstance(result, dict):
                    # PostgreSQL с RealDictCursor или SQLite Row (можно использовать как dict)
                    total_predictions = result.get('count', result.get('COUNT(*)', result.get(0, 0)))
                elif isinstance(result, tuple):
                    # PostgreSQL обычный cursor или SQLite tuple
                    total_predictions = result[0]
                elif hasattr(result, '__getitem__'):
                    # SQLite Row объект - можно обращаться по индексу
                    total_predictions = result[0]
                else:
                    total_predictions = int(result) if result else 0
                
                # Преобразуем в int на всякий случай
                total_predictions = int(total_predictions) if total_predictions else 0
                
                # Обновляем локальный счетчик для синхронизации
                self.prediction_count = max(self.prediction_count, total_predictions)
            
            conn.close()
        except Exception as e:
            logger.warning(f"Could not get prediction count from database: {e}")
            # Используем локальный счетчик как fallback
            total_predictions = self.prediction_count
        
        return {
            "enabled": self.enabled,
            "weights": self.weights.copy(),
            "prediction_count": total_predictions,
            "update_interval": self.update_interval,
            "next_weight_update": self.update_interval
            - (total_predictions % self.update_interval),
        }


# Global instance
ensemble_learning = EnsembleLearningSystem()


def predict_ensemble(features: Dict[str, Any], pdf_path: str = None) -> Dict[str, Any]:
    """Make ensemble prediction"""
    return ensemble_learning.predict_ensemble(features, pdf_path)


def get_ensemble_status() -> Dict[str, Any]:
    """Get ensemble system status"""
    return ensemble_learning.get_status()


def force_weight_update():
    """Force weight update based on recent performance"""
    ensemble_learning._update_weights()


if __name__ == "__main__":
    # Test the ensemble learning system
    logging.basicConfig(level=logging.INFO)

    print("Testing Ensemble Learning System...")

    # Test features
    test_features = {
        "text": "Сбербанк России успешно выполнил операцию на сумму 1000 рублей",
        "text_length": 50,
        "amount": 1000,
        "has_date": 1,
        "has_time": 1,
        "has_amount": 1,
        "has_status": 1,
        "has_sberbank": 1,
        "has_success_status": 1,
    }

    # Test prediction
    result = predict_ensemble(test_features)
    print(f"Ensemble prediction: {result}")

    # Test status
    status = get_ensemble_status()
    print(f"Ensemble status: {status}")
