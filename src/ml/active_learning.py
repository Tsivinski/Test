"""
Active Learning System for PDF Check Authentication

This module implements uncertainty detection, diversity sampling,
and priority queue management for checks requiring manual review.
"""

import logging
from datetime import datetime
from typing import Dict, List, Optional, Tuple

import numpy as np
from sklearn.cluster import KMeans
from sklearn.preprocessing import StandardScaler

from src.config import ADMIN_NOTIFICATION_THRESHOLD, UNCERTAIN_CONFIDENCE_THRESHOLD
from src.db import (
    get_recent_corrections,
    get_uncertain_predictions,
    log_correction_event,
    mark_prediction_corrected,
)

logger = logging.getLogger(__name__)


class ActiveLearningSelector:
    """Active learning selector for identifying uncertain predictions"""

    def __init__(self):
        self.uncertainty_threshold = UNCERTAIN_CONFIDENCE_THRESHOLD
        self.notification_threshold = ADMIN_NOTIFICATION_THRESHOLD

    def select_uncertain_samples(self, limit: int = 50) -> List[Dict]:
        """
        Select samples with low confidence that need manual review

        Args:
            limit: Maximum number of samples to return

        Returns:
            List of uncertain predictions with metadata
        """
        try:
            uncertain_predictions = get_uncertain_predictions(
                confidence_threshold=self.uncertainty_threshold, limit=limit
            )

            logger.info(f"Found {len(uncertain_predictions)} uncertain predictions")
            return uncertain_predictions

        except Exception as e:
            logger.error(f"Error selecting uncertain samples: {e}")
            return []

    def diversity_sampling(
        self, predictions: List[Dict], n_samples: int = 10
    ) -> List[Dict]:
        """
        Select diverse samples using clustering to avoid redundant reviews

        Args:
            predictions: List of uncertain predictions
            n_samples: Number of diverse samples to select

        Returns:
            List of diverse predictions for review
        """
        if len(predictions) <= n_samples:
            return predictions

        try:
            # Extract features for clustering
            features = []
            for pred in predictions:
                # Use confidence, timestamp, and basic features
                feature_vector = [
                    pred.get("confidence", 0.0),
                    pred.get("predicted_amount", 0.0) or 0.0,
                    hash(pred.get("predicted_bank", "")) % 1000,  # Bank hash
                    hash(pred.get("predicted_status", "")) % 100,  # Status hash
                ]
                features.append(feature_vector)

            if not features:
                return predictions[:n_samples]

            # Normalize features
            scaler = StandardScaler()
            features_scaled = scaler.fit_transform(features)

            # Cluster the predictions
            n_clusters = min(n_samples, len(predictions))
            kmeans = KMeans(n_clusters=n_clusters, random_state=42, n_init=10)
            cluster_labels = kmeans.fit_predict(features_scaled)

            # Select one sample from each cluster
            selected_indices = []
            for cluster_id in range(n_clusters):
                cluster_indices = np.where(cluster_labels == cluster_id)[0]
                if len(cluster_indices) > 0:
                    # Select the most uncertain sample from each cluster
                    cluster_confidences = [
                        predictions[i].get("confidence", 0.0) for i in cluster_indices
                    ]
                    most_uncertain_idx = cluster_indices[np.argmin(cluster_confidences)]
                    selected_indices.append(most_uncertain_idx)

            # Return selected predictions
            selected_predictions = [predictions[i] for i in selected_indices]
            logger.info(
                f"Selected {len(selected_predictions)} diverse samples from {len(predictions)} uncertain predictions"
            )

            return selected_predictions

        except Exception as e:
            logger.error(f"Error in diversity sampling: {e}")
            # Fallback to simple selection
            return predictions[:n_samples]

    def get_priority_queue(self, limit: int = 20) -> List[Dict]:
        """
        Get priority queue of checks needing review

        Args:
            limit: Maximum number of checks to return

        Returns:
            List of high-priority checks for review
        """
        try:
            # Get uncertain predictions
            uncertain_predictions = self.select_uncertain_samples(limit * 2)

            if not uncertain_predictions:
                return []

            # Apply diversity sampling
            diverse_samples = self.diversity_sampling(uncertain_predictions, limit)

            # Sort by confidence (lowest first) and timestamp (newest first)
            diverse_samples.sort(
                key=lambda x: (x.get("confidence", 0.0), -hash(x.get("timestamp", "")))
            )

            return diverse_samples[:limit]

        except Exception as e:
            logger.error(f"Error getting priority queue: {e}")
            return []

    def should_notify_admin(self) -> Tuple[bool, int]:
        """
        Check if admin should be notified about uncertain checks

        Returns:
            Tuple of (should_notify, count)
        """
        try:
            uncertain_count = len(self.select_uncertain_samples(limit=100))
            should_notify = uncertain_count >= self.notification_threshold

            return should_notify, uncertain_count

        except Exception as e:
            logger.error(f"Error checking notification status: {e}")
            return False, 0

    def mark_as_reviewed(
        self, prediction_id: int, corrected_prediction: Optional[str] = None
    ) -> bool:
        """
        Mark a prediction as reviewed and optionally log correction

        Args:
            prediction_id: ID of the prediction to mark
            corrected_prediction: Corrected prediction if different from original

        Returns:
            True if successful
        """
        try:
            # Mark as corrected in database
            mark_prediction_corrected(prediction_id)

            # If correction provided, log it
            if corrected_prediction:
                # Get original prediction for comparison
                uncertain_predictions = get_uncertain_predictions(limit=1000)
                original_pred = None
                check_id = None

                for pred in uncertain_predictions:
                    if pred["id"] == prediction_id:
                        original_pred = pred.get("predicted_bank", "")
                        check_id = pred.get("check_id")
                        break

                if original_pred and check_id:
                    log_correction_event(
                        check_id=check_id,
                        original_prediction=original_pred,
                        corrected_prediction=corrected_prediction,
                    )

            logger.info(f"Marked prediction {prediction_id} as reviewed")
            return True

        except Exception as e:
            logger.error(f"Error marking prediction as reviewed: {e}")
            return False

    def get_review_statistics(self) -> Dict:
        """
        Get statistics about the review queue

        Returns:
            Dict with review statistics
        """
        try:
            uncertain_predictions = self.select_uncertain_samples(limit=1000)
            total_uncertain = len(uncertain_predictions)

            # Count by confidence ranges
            confidence_ranges = {
                "very_low": 0,  # < 0.3
                "low": 0,  # 0.3 - 0.5
                "medium": 0,  # 0.5 - 0.7
            }

            for pred in uncertain_predictions:
                conf = pred.get("confidence", 0.0)
                if conf < 0.3:
                    confidence_ranges["very_low"] += 1
                elif conf < 0.5:
                    confidence_ranges["low"] += 1
                else:
                    confidence_ranges["medium"] += 1

            # Count by bank
            bank_counts = {}
            for pred in uncertain_predictions:
                bank = pred.get("predicted_bank", "Unknown")
                bank_counts[bank] = bank_counts.get(bank, 0) + 1

            return {
                "total_uncertain": total_uncertain,
                "confidence_ranges": confidence_ranges,
                "bank_distribution": bank_counts,
                "notification_threshold": self.notification_threshold,
                "uncertainty_threshold": self.uncertainty_threshold,
                "should_notify_admin": total_uncertain >= self.notification_threshold,
            }

        except Exception as e:
            logger.error(f"Error getting review statistics: {e}")
            return {
                "total_uncertain": 0,
                "confidence_ranges": {},
                "bank_distribution": {},
                "notification_threshold": self.notification_threshold,
                "uncertainty_threshold": self.uncertainty_threshold,
                "should_notify_admin": False,
            }


# Global instance
active_learning = ActiveLearningSelector()


def get_uncertain_checks(limit: int = 50) -> List[Dict]:
    """Get uncertain checks that need review"""
    return active_learning.select_uncertain_samples(limit)


def get_priority_review_queue(limit: int = 20) -> List[Dict]:
    """Get priority queue of checks for review"""
    return active_learning.get_priority_queue(limit)


def should_notify_admin() -> Tuple[bool, int]:
    """Check if admin should be notified"""
    return active_learning.should_notify_admin()


def mark_check_reviewed(
    prediction_id: int, corrected_prediction: Optional[str] = None
) -> bool:
    """Mark a check as reviewed"""
    return active_learning.mark_as_reviewed(prediction_id, corrected_prediction)


def get_review_statistics() -> Dict:
    """Get review queue statistics"""
    return active_learning.get_review_statistics()


if __name__ == "__main__":
    # Test the active learning system
    logging.basicConfig(level=logging.INFO)

    print("Testing Active Learning System...")

    # Test uncertain checks
    uncertain = get_uncertain_checks(limit=10)
    print(f"Found {len(uncertain)} uncertain checks")

    # Test priority queue
    priority_queue = get_priority_review_queue(limit=5)
    print(f"Priority queue: {len(priority_queue)} checks")

    # Test notification status
    should_notify, count = should_notify_admin()
    print(f"Should notify admin: {should_notify} (count: {count})")

    # Test statistics
    stats = get_review_statistics()
    print(f"Review statistics: {stats}")
