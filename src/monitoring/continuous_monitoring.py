"""
Continuous Monitoring System for PDF Check Authentication

This module implements continuous evaluation, performance monitoring,
concept drift detection, and automated alerts.
"""

import logging
import statistics
import threading
import time
from collections import deque
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

from src.config import DRIFT_DETECTION_THRESHOLD, PERFORMANCE_CHECK_INTERVAL
from src.db import (
    get_labeled_checks_count,
    get_recent_corrections,
    get_recent_performance_metrics,
    log_performance_metrics,
)

logger = logging.getLogger(__name__)


class ContinuousEvaluation:
    """Continuous evaluation and monitoring system"""

    def __init__(self):
        self.check_interval = PERFORMANCE_CHECK_INTERVAL  # minutes
        self.drift_threshold = DRIFT_DETECTION_THRESHOLD
        self.is_monitoring = False
        self.monitor_thread = None

        # Performance tracking
        self.performance_history = deque(maxlen=100)  # Keep last 100 measurements
        self.alert_history = deque(maxlen=50)  # Keep last 50 alerts

        # Drift detection
        self.baseline_metrics = None
        self.drift_detected = False
        self.last_drift_check = None

        logger.info("Continuous Evaluation System initialized")

    def start_monitoring(self):
        """Start continuous monitoring"""
        if self.is_monitoring:
            logger.warning("Monitoring is already running")
            return

        self.is_monitoring = True
        self.monitor_thread = threading.Thread(
            target=self._monitoring_loop, daemon=True
        )
        self.monitor_thread.start()
        logger.info(
            f"Continuous monitoring started (interval: {self.check_interval} minutes)"
        )

    def stop_monitoring(self):
        """Stop continuous monitoring"""
        self.is_monitoring = False
        if self.monitor_thread:
            self.monitor_thread.join(timeout=5)
        logger.info("Continuous monitoring stopped")

    def _monitoring_loop(self):
        """Main monitoring loop"""
        while self.is_monitoring:
            try:
                # Perform monitoring checks
                self._check_performance()
                self._check_concept_drift()
                self._check_system_health()

                # Sleep for the configured interval
                time.sleep(self.check_interval * 60)  # Convert minutes to seconds

            except Exception as e:
                logger.error(f"Error in monitoring loop: {e}")
                time.sleep(60)  # Sleep 1 minute on error

    def _check_performance(self):
        """Check current performance metrics"""
        try:
            # Get recent performance metrics
            recent_metrics = get_recent_performance_metrics(limit=10)

            if not recent_metrics:
                logger.debug("No recent performance metrics found")
                return

            # Calculate current performance
            current_performance = self._calculate_current_performance(recent_metrics)

            # Store in history
            self.performance_history.append(
                {
                    "timestamp": datetime.utcnow().isoformat(),
                    "metrics": current_performance,
                }
            )

            # Log performance metrics
            if current_performance:
                log_performance_metrics(
                    model_type="ensemble",
                    accuracy=current_performance.get("accuracy"),
                    precision=current_performance.get("precision"),
                    recall=current_performance.get("recall"),
                    f1_score=current_performance.get("f1_score"),
                    sample_size=current_performance.get("sample_size"),
                )

            logger.debug(f"Performance check completed: {current_performance}")

        except Exception as e:
            logger.error(f"Error checking performance: {e}")

    def _calculate_current_performance(
        self, recent_metrics: List[Dict]
    ) -> Dict[str, float]:
        """Calculate current performance from recent metrics"""
        try:
            if not recent_metrics:
                return {}

            # Calculate averages
            accuracies = [
                m.get("accuracy", 0.0)
                for m in recent_metrics
                if m.get("accuracy") is not None
            ]
            precisions = [
                m.get("precision", 0.0)
                for m in recent_metrics
                if m.get("precision") is not None
            ]
            recalls = [
                m.get("recall", 0.0)
                for m in recent_metrics
                if m.get("recall") is not None
            ]
            f1_scores = [
                m.get("f1_score", 0.0)
                for m in recent_metrics
                if m.get("f1_score") is not None
            ]
            sample_sizes = [
                m.get("sample_size", 0)
                for m in recent_metrics
                if m.get("sample_size") is not None
            ]

            return {
                "accuracy": statistics.mean(accuracies) if accuracies else 0.0,
                "precision": statistics.mean(precisions) if precisions else 0.0,
                "recall": statistics.mean(recalls) if recalls else 0.0,
                "f1_score": statistics.mean(f1_scores) if f1_scores else 0.0,
                "sample_size": sum(sample_sizes) if sample_sizes else 0,
                "measurement_count": len(recent_metrics),
            }

        except Exception as e:
            logger.error(f"Error calculating current performance: {e}")
            return {}

    def _check_concept_drift(self):
        """Check for concept drift in the data"""
        try:
            # Get recent corrections for drift analysis
            recent_corrections = get_recent_corrections(limit=50)

            if len(recent_corrections) < 10:  # Need minimum data for drift detection
                return

            # Calculate current error rate
            current_error_rate = self._calculate_error_rate(recent_corrections)

            # Initialize baseline if not set
            if self.baseline_metrics is None:
                self.baseline_metrics = {
                    "error_rate": current_error_rate,
                    "timestamp": datetime.utcnow().isoformat(),
                    "sample_size": len(recent_corrections),
                }
                logger.info(
                    f"Baseline metrics established: error_rate={current_error_rate:.3f}"
                )
                return

            # Check for drift
            baseline_error_rate = self.baseline_metrics["error_rate"]
            error_rate_change = abs(current_error_rate - baseline_error_rate)

            if error_rate_change > self.drift_threshold:
                self.drift_detected = True
                self.last_drift_check = datetime.utcnow().isoformat()

                # Generate drift alert
                alert = {
                    "type": "concept_drift",
                    "severity": (
                        "high"
                        if error_rate_change > self.drift_threshold * 2
                        else "medium"
                    ),
                    "message": f"Concept drift detected: error rate changed from {baseline_error_rate:.3f} to {current_error_rate:.3f} (change: {error_rate_change:.3f})",
                    "baseline_error_rate": baseline_error_rate,
                    "current_error_rate": current_error_rate,
                    "change": error_rate_change,
                    "threshold": self.drift_threshold,
                    "timestamp": datetime.utcnow().isoformat(),
                }

                self.alert_history.append(alert)
                logger.warning(f"CONCEPT DRIFT DETECTED: {alert['message']}")

                # Update baseline
                self.baseline_metrics = {
                    "error_rate": current_error_rate,
                    "timestamp": datetime.utcnow().isoformat(),
                    "sample_size": len(recent_corrections),
                }
            else:
                self.drift_detected = False

        except Exception as e:
            logger.error(f"Error checking concept drift: {e}")

    def _calculate_error_rate(self, corrections: List[Dict]) -> float:
        """Calculate error rate from corrections"""
        try:
            if not corrections:
                return 0.0

            negative_corrections = sum(1 for c in corrections if c.get("reward", 0) < 0)
            return negative_corrections / len(corrections)

        except Exception as e:
            logger.error(f"Error calculating error rate: {e}")
            return 0.0

    def _check_system_health(self):
        """Check overall system health"""
        try:
            health_issues = []

            # Check labeled data availability
            labeled_count = get_labeled_checks_count()
            if labeled_count < 10:
                health_issues.append(
                    {
                        "type": "insufficient_data",
                        "severity": "medium",
                        "message": f"Low labeled data count: {labeled_count} (minimum: 10)",
                    }
                )

            # Check recent performance
            if self.performance_history:
                latest_performance = self.performance_history[-1]["metrics"]
                accuracy = latest_performance.get("accuracy", 0.0)

                if accuracy < 0.7:  # Below 70% accuracy
                    health_issues.append(
                        {
                            "type": "low_accuracy",
                            "severity": "high",
                            "message": f"Low accuracy: {accuracy:.3f} (threshold: 0.7)",
                        }
                    )

            # Check for too many recent alerts
            recent_alerts = [
                a
                for a in self.alert_history
                if self._is_recent(a.get("timestamp", ""), hours=24)
            ]
            if len(recent_alerts) > 5:
                health_issues.append(
                    {
                        "type": "excessive_alerts",
                        "severity": "medium",
                        "message": f"Too many alerts in last 24h: {len(recent_alerts)}",
                    }
                )

            # Log health issues
            for issue in health_issues:
                self.alert_history.append(
                    {
                        "type": "system_health",
                        "severity": issue["severity"],
                        "message": issue["message"],
                        "timestamp": datetime.utcnow().isoformat(),
                    }
                )

                if issue["severity"] == "high":
                    logger.error(f"SYSTEM HEALTH ISSUE: {issue['message']}")
                else:
                    logger.warning(f"System health issue: {issue['message']}")

        except Exception as e:
            logger.error(f"Error checking system health: {e}")

    def _is_recent(self, timestamp: str, hours: int = 24) -> bool:
        """Check if timestamp is within specified hours"""
        try:
            if not timestamp:
                return False

            dt = datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
            cutoff = datetime.utcnow() - timedelta(hours=hours)
            return dt >= cutoff

        except:
            return False

    def get_performance_trends(self, days: int = 7) -> Dict[str, Any]:
        """Get performance trends over time"""
        try:
            # Get performance history
            recent_metrics = get_recent_performance_metrics(
                limit=days * 24
            )  # Assume hourly measurements

            if not recent_metrics:
                return {"status": "no_data", "message": "No performance data available"}

            # Group by day
            daily_performance = {}
            for metric in recent_metrics:
                timestamp = metric.get("timestamp", "")
                if timestamp:
                    try:
                        dt = datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
                        day_key = dt.strftime("%Y-%m-%d")

                        if day_key not in daily_performance:
                            daily_performance[day_key] = []
                        daily_performance[day_key].append(metric)
                    except:
                        continue

            # Calculate daily averages
            daily_averages = {}
            for day, metrics in daily_performance.items():
                accuracies = [
                    m.get("accuracy", 0.0)
                    for m in metrics
                    if m.get("accuracy") is not None
                ]
                if accuracies:
                    daily_averages[day] = {
                        "accuracy": statistics.mean(accuracies),
                        "measurement_count": len(metrics),
                    }

            # Calculate trends
            if len(daily_averages) >= 2:
                days = sorted(daily_averages.keys())
                first_accuracy = daily_averages[days[0]]["accuracy"]
                last_accuracy = daily_averages[days[-1]]["accuracy"]
                accuracy_trend = last_accuracy - first_accuracy
            else:
                accuracy_trend = 0.0

            return {
                "status": "success",
                "daily_performance": daily_averages,
                "accuracy_trend": accuracy_trend,
                "trend_direction": (
                    "improving"
                    if accuracy_trend > 0.01
                    else "declining" if accuracy_trend < -0.01 else "stable"
                ),
                "total_days": len(daily_averages),
                "average_accuracy": (
                    statistics.mean([d["accuracy"] for d in daily_averages.values()])
                    if daily_averages
                    else 0.0
                ),
            }

        except Exception as e:
            logger.error(f"Error getting performance trends: {e}")
            return {"status": "error", "message": str(e)}

    def get_system_status(self) -> Dict[str, Any]:
        """Get current system status"""
        try:
            # Get current performance
            recent_metrics = get_recent_performance_metrics(limit=1)
            current_performance = (
                self._calculate_current_performance(recent_metrics)
                if recent_metrics
                else {}
            )

            # Get recent alerts
            recent_alerts = [
                a
                for a in self.alert_history
                if self._is_recent(a.get("timestamp", ""), hours=24)
            ]

            # Count alerts by severity
            alert_counts = {"high": 0, "medium": 0, "low": 0}
            for alert in recent_alerts:
                severity = alert.get("severity", "low")
                alert_counts[severity] += 1

            return {
                "monitoring_active": self.is_monitoring,
                "last_check": (
                    self.performance_history[-1]["timestamp"]
                    if self.performance_history
                    else None
                ),
                "current_performance": current_performance,
                "baseline_metrics": self.baseline_metrics,
                "drift_detected": self.drift_detected,
                "last_drift_check": self.last_drift_check,
                "recent_alerts": {
                    "total": len(recent_alerts),
                    "by_severity": alert_counts,
                    "latest": recent_alerts[-1] if recent_alerts else None,
                },
                "system_health": {
                    "status": (
                        "healthy"
                        if alert_counts["high"] == 0
                        else "degraded" if alert_counts["high"] < 3 else "critical"
                    ),
                    "labeled_data_count": get_labeled_checks_count(),
                    "performance_history_size": len(self.performance_history),
                },
            }

        except Exception as e:
            logger.error(f"Error getting system status: {e}")
            return {"error": str(e)}

    def force_performance_check(self) -> Dict[str, Any]:
        """Force an immediate performance check"""
        try:
            self._check_performance()
            return {
                "status": "success",
                "message": "Performance check completed",
                "timestamp": datetime.utcnow().isoformat(),
            }
        except Exception as e:
            logger.error(f"Error in forced performance check: {e}")
            return {"status": "error", "message": str(e)}

    def reset_baseline(self):
        """Reset baseline metrics for drift detection"""
        self.baseline_metrics = None
        self.drift_detected = False
        logger.info("Baseline metrics reset")


# Global instance
continuous_evaluation = ContinuousEvaluation()


def start_continuous_monitoring():
    """Start continuous monitoring"""
    continuous_evaluation.start_monitoring()


def stop_continuous_monitoring():
    """Stop continuous monitoring"""
    continuous_evaluation.stop_monitoring()


def get_performance_trends(days: int = 7) -> Dict[str, Any]:
    """Get performance trends"""
    return continuous_evaluation.get_performance_trends(days)


def get_system_status() -> Dict[str, Any]:
    """Get system status"""
    return continuous_evaluation.get_system_status()


def force_performance_check() -> Dict[str, Any]:
    """Force performance check"""
    return continuous_evaluation.force_performance_check()


def reset_monitoring_baseline():
    """Reset monitoring baseline"""
    continuous_evaluation.reset_baseline()


if __name__ == "__main__":
    # Test the continuous monitoring system
    logging.basicConfig(level=logging.INFO)

    print("Testing Continuous Monitoring System...")

    # Test system status
    status = get_system_status()
    print(f"System status: {status}")

    # Test performance trends
    trends = get_performance_trends(days=7)
    print(f"Performance trends: {trends}")

    # Test forced performance check
    check_result = force_performance_check()
    print(f"Forced performance check: {check_result}")
