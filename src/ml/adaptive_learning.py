"""
Adaptive Learning System for PDF Check Authentication

This module implements automatic retraining based on new labeled data,
confidence monitoring, and performance tracking.
"""

import logging
import os
import subprocess
import threading
import time
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Tuple

from src.config import (
    AUTO_RETRAIN_THRESHOLD,
    CONFIDENCE_THRESHOLD,
    MIN_CHECKS_FOR_TRAINING,
    PERFORMANCE_CHECK_INTERVAL,
)
from src.db import (
    get_labeled_checks_count,
    get_recent_labeled_checks,
    get_recent_performance_metrics,
    log_performance_metrics,
    log_retraining_event,
)

logger = logging.getLogger(__name__)


class AdaptiveLearningSystem:
    """Adaptive learning system that automatically retrains models based on new data"""

    def __init__(self):
        self.last_retrain_count = 0
        self.last_retrain_time = None
        self.is_retraining = False
        self.retrain_lock = threading.Lock()

        # Initialize with current labeled count
        self.last_retrain_count = get_labeled_checks_count()

        logger.info(
            f"Adaptive Learning System initialized. Current labeled checks: {self.last_retrain_count}"
        )

    def check_and_retrain(self, force=False) -> Dict:
        """
        Check if retraining is needed and trigger it if conditions are met

        Args:
            force: Force retraining regardless of conditions

        Returns:
            Dict with retraining status and details
        """
        with self.retrain_lock:
            if self.is_retraining:
                return {
                    "status": "retraining_in_progress",
                    "message": "Retraining is already in progress",
                }

            current_count = get_labeled_checks_count()
            new_checks = current_count - self.last_retrain_count

            # Check conditions for retraining
            should_retrain = force or (
                new_checks >= AUTO_RETRAIN_THRESHOLD
                and current_count >= MIN_CHECKS_FOR_TRAINING
            )

            if not should_retrain:
                return {
                    "status": "no_retrain_needed",
                    "message": f"Need {AUTO_RETRAIN_THRESHOLD - new_checks} more labeled checks for auto-retraining",
                    "current_count": current_count,
                    "new_checks": new_checks,
                    "threshold": AUTO_RETRAIN_THRESHOLD,
                }

            # Start retraining
            return self._trigger_retraining(new_checks, current_count)

    def _trigger_retraining(self, new_checks: int, total_checks: int) -> Dict:
        """Trigger the actual retraining process"""
        self.is_retraining = True
        start_time = time.time()

        try:
            logger.info(
                f"Starting adaptive retraining. New checks: {new_checks}, Total: {total_checks}"
            )

            # Get performance before retraining
            performance_before = self._get_current_performance()

            # Run retraining
            retrain_success = self._run_retraining()

            # Calculate duration
            duration = time.time() - start_time

            # Get performance after retraining
            performance_after = self._get_current_performance()

            # Log retraining event
            log_retraining_event(
                trigger_reason="adaptive_learning",
                new_checks_count=new_checks,
                duration_seconds=duration,
                accuracy_before=performance_before.get("accuracy"),
                accuracy_after=performance_after.get("accuracy"),
            )

            # Update counters
            self.last_retrain_count = total_checks
            self.last_retrain_time = datetime.utcnow()

            result = {
                "status": (
                    "retraining_completed" if retrain_success else "retraining_failed"
                ),
                "message": f'Retraining {"completed" if retrain_success else "failed"} in {duration:.2f}s',
                "new_checks": new_checks,
                "total_checks": total_checks,
                "duration_seconds": duration,
                "performance_before": performance_before,
                "performance_after": performance_after,
            }

            logger.info(f"Adaptive retraining completed: {result}")
            return result

        except Exception as e:
            logger.error(f"Error during adaptive retraining: {e}")
            return {
                "status": "retraining_error",
                "message": f"Error during retraining: {str(e)}",
                "new_checks": new_checks,
                "total_checks": total_checks,
            }
        finally:
            self.is_retraining = False

    def _run_retraining(self) -> bool:
        """Run the actual retraining process"""
        try:
            # Use the isolated training script
            result = subprocess.run(
                ["python", "train_isolated.py"],
                capture_output=True,
                text=True,
                timeout=300,
            )  # 5 minute timeout

            if result.returncode == 0:
                logger.info("Retraining completed successfully")
                return True
            else:
                logger.error(f"Retraining failed with return code {result.returncode}")
                logger.error(f"Error output: {result.stderr}")
                return False

        except subprocess.TimeoutExpired:
            logger.error("Retraining timed out after 5 minutes")
            return False
        except Exception as e:
            logger.error(f"Error running retraining: {e}")
            return False

    def _get_current_performance(self) -> Dict:
        """Get current model performance metrics"""
        try:
            # Get recent performance metrics
            recent_metrics = get_recent_performance_metrics(limit=1)

            if recent_metrics:
                latest = recent_metrics[0]
                return {
                    "accuracy": latest.get("accuracy"),
                    "precision": latest.get("precision"),
                    "recall": latest.get("recall"),
                    "f1_score": latest.get("f1_score"),
                    "sample_size": latest.get("sample_size"),
                    "timestamp": latest.get("timestamp"),
                }
            else:
                return {
                    "accuracy": None,
                    "precision": None,
                    "recall": None,
                    "f1_score": None,
                    "sample_size": None,
                    "timestamp": None,
                }
        except Exception as e:
            logger.error(f"Error getting current performance: {e}")
            return {}

    def get_status(self) -> Dict:
        """Get current status of the adaptive learning system"""
        current_count = get_labeled_checks_count()
        new_checks = current_count - self.last_retrain_count

        return {
            "is_retraining": self.is_retraining,
            "current_labeled_count": current_count,
            "last_retrain_count": self.last_retrain_count,
            "new_checks_since_retrain": new_checks,
            "retrain_threshold": AUTO_RETRAIN_THRESHOLD,
            "min_checks_for_training": MIN_CHECKS_FOR_TRAINING,
            "last_retrain_time": (
                self.last_retrain_time.isoformat() if self.last_retrain_time else None
            ),
            "can_retrain": new_checks >= AUTO_RETRAIN_THRESHOLD
            and current_count >= MIN_CHECKS_FOR_TRAINING,
            "confidence_threshold": CONFIDENCE_THRESHOLD,
        }

    def force_retrain(self) -> Dict:
        """Force a retraining regardless of conditions"""
        logger.info("Force retraining requested")
        return self.check_and_retrain(force=True)

    def reset_counters(self):
        """Reset the retraining counters (useful for testing)"""
        self.last_retrain_count = get_labeled_checks_count()
        self.last_retrain_time = None
        logger.info("Adaptive learning counters reset")


# Global instance
adaptive_learning = AdaptiveLearningSystem()


def check_and_retrain(force=False) -> Dict:
    """Convenience function to check and retrain"""
    return adaptive_learning.check_and_retrain(force=force)


def get_adaptive_learning_status() -> Dict:
    """Get adaptive learning system status"""
    return adaptive_learning.get_status()


def force_retrain() -> Dict:
    """Force retraining"""
    return adaptive_learning.force_retrain()


def start_background_monitoring():
    """Start background monitoring for adaptive learning"""

    def monitor_loop():
        while True:
            try:
                # Check if retraining is needed
                result = adaptive_learning.check_and_retrain()

                if result["status"] == "retraining_completed":
                    logger.info(f"Background retraining completed: {result['message']}")
                elif result["status"] == "no_retrain_needed":
                    logger.debug(f"Background check: {result['message']}")

                # Sleep for the configured interval
                time.sleep(
                    PERFORMANCE_CHECK_INTERVAL * 60
                )  # Convert minutes to seconds

            except Exception as e:
                logger.error(f"Error in adaptive learning background monitoring: {e}")
                time.sleep(60)  # Sleep 1 minute on error

    # Start monitoring thread
    monitor_thread = threading.Thread(target=monitor_loop, daemon=True)
    monitor_thread.start()
    logger.info(
        f"Adaptive learning background monitoring started (interval: {PERFORMANCE_CHECK_INTERVAL} minutes)"
    )


if __name__ == "__main__":
    # Test the adaptive learning system
    logging.basicConfig(level=logging.INFO)

    print("Testing Adaptive Learning System...")
    print(f"Status: {get_adaptive_learning_status()}")

    # Test force retraining
    print("\nTesting force retraining...")
    result = force_retrain()
    print(f"Result: {result}")
