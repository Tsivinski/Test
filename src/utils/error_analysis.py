"""
Error Analysis System for PDF Check Authentication

This module analyzes prediction errors, categorizes mistakes,
and generates auto-correction rules for common error patterns.
"""

import json
import logging
import re
from collections import Counter, defaultdict
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional, Tuple

from src.db import get_recent_corrections, get_uncertain_predictions

logger = logging.getLogger(__name__)


class ErrorAnalysisSystem:
    """System for analyzing and categorizing prediction errors"""

    def __init__(self):
        self.error_categories = {
            "bank_misidentification": "Incorrect bank identification",
            "amount_extraction": "Incorrect amount extraction",
            "status_detection": "Incorrect status detection",
            "date_time_parsing": "Incorrect date/time parsing",
            "confidence_calibration": "Overconfident or underconfident predictions",
            "feature_extraction": "Missing or incorrect feature extraction",
            "model_bias": "Systematic model bias",
            "data_quality": "Poor input data quality",
        }

        self.auto_correction_rules = []
        self.error_patterns = defaultdict(list)

        logger.info("Error Analysis System initialized")

    def analyze_recent_errors(self, days: int = 7, limit: int = 100) -> Dict[str, Any]:
        """
        Analyze recent prediction errors

        Args:
            days: Number of days to look back
            limit: Maximum number of corrections to analyze

        Returns:
            Dict with error analysis results
        """
        try:
            # Get recent corrections
            corrections = get_recent_corrections(limit=limit)

            if not corrections:
                return {
                    "status": "no_data",
                    "message": "No recent corrections found",
                    "analysis": {},
                }

            # Categorize errors
            error_analysis = self._categorize_errors(corrections)

            # Find patterns
            patterns = self._find_error_patterns(corrections)

            # Generate auto-correction rules
            auto_rules = self._generate_auto_correction_rules(corrections, patterns)

            # Calculate error rates
            error_rates = self._calculate_error_rates(corrections)

            return {
                "status": "analyzed",
                "total_corrections": len(corrections),
                "analysis_period_days": days,
                "error_categories": error_analysis,
                "error_patterns": patterns,
                "auto_correction_rules": auto_rules,
                "error_rates": error_rates,
                "recommendations": self._generate_recommendations(
                    error_analysis, patterns
                ),
            }

        except Exception as e:
            logger.error(f"Error analyzing recent errors: {e}")
            return {"status": "error", "message": str(e), "analysis": {}}

    def _categorize_errors(self, corrections: List[Dict]) -> Dict[str, Any]:
        """Categorize errors by type"""
        try:
            categories = defaultdict(list)

            for correction in corrections:
                original = correction.get("original_prediction", "")
                corrected = correction.get("corrected_prediction", "")
                filename = correction.get("filename", "")

                # Determine error category
                category = self._determine_error_category(original, corrected, filename)
                categories[category].append(
                    {
                        "id": correction.get("id"),
                        "filename": filename,
                        "original": original,
                        "corrected": corrected,
                        "timestamp": correction.get("timestamp"),
                        "reward": correction.get("reward", 0),
                    }
                )

            # Calculate statistics for each category
            category_stats = {}
            for category, errors in categories.items():
                category_stats[category] = {
                    "count": len(errors),
                    "percentage": (len(errors) / len(corrections)) * 100,
                    "description": self.error_categories.get(
                        category, "Unknown error type"
                    ),
                    "recent_errors": errors[-5:],  # Last 5 errors in this category
                    "common_patterns": self._find_common_patterns_in_category(errors),
                }

            return category_stats

        except Exception as e:
            logger.error(f"Error categorizing errors: {e}")
            return {}

    def _determine_error_category(
        self, original: str, corrected: str, filename: str
    ) -> str:
        """Determine the category of an error"""
        try:
            # Bank misidentification
            if self._is_bank_error(original, corrected):
                return "bank_misidentification"

            # Amount extraction error (if we had amount data)
            if self._is_amount_error(original, corrected):
                return "amount_extraction"

            # Status detection error
            if self._is_status_error(original, corrected):
                return "status_detection"

            # Date/time parsing error
            if self._is_datetime_error(original, corrected):
                return "date_time_parsing"

            # Confidence calibration error
            if self._is_confidence_error(original, corrected):
                return "confidence_calibration"

            # Default to data quality
            return "data_quality"

        except Exception as e:
            logger.error(f"Error determining error category: {e}")
            return "data_quality"

    def _is_bank_error(self, original: str, corrected: str) -> bool:
        """Check if this is a bank identification error"""
        # List of known banks
        banks = [
            "Сбербанк",
            "ВТБ",
            "Т-Банк",
            "Альфабанк",
            "ПСБ",
            "Райффайзен",
            "Неизвестно",
        ]

        # Check if both original and corrected are banks
        original_is_bank = any(bank in original for bank in banks)
        corrected_is_bank = any(bank in corrected for bank in banks)

        return original_is_bank and corrected_is_bank and original != corrected

    def _is_amount_error(self, original: str, corrected: str) -> bool:
        """Check if this is an amount extraction error"""
        # Look for numeric patterns
        original_nums = re.findall(r"\d+", original)
        corrected_nums = re.findall(r"\d+", corrected)

        return (
            len(original_nums) > 0
            and len(corrected_nums) > 0
            and original_nums != corrected_nums
        )

    def _is_status_error(self, original: str, corrected: str) -> bool:
        """Check if this is a status detection error"""
        status_words = [
            "успешно",
            "выполнен",
            "оплачено",
            "отклонен",
            "ошибка",
            "неизвестно",
        ]

        original_has_status = any(word in original.lower() for word in status_words)
        corrected_has_status = any(word in corrected.lower() for word in status_words)

        return original_has_status and corrected_has_status and original != corrected

    def _is_datetime_error(self, original: str, corrected: str) -> bool:
        """Check if this is a date/time parsing error"""
        # Look for date/time patterns
        date_pattern = r"\d{1,2}[./]\d{1,2}[./]\d{2,4}"
        time_pattern = r"\d{1,2}:\d{2}"

        original_has_datetime = bool(
            re.search(date_pattern, original) or re.search(time_pattern, original)
        )
        corrected_has_datetime = bool(
            re.search(date_pattern, corrected) or re.search(time_pattern, corrected)
        )

        return (
            original_has_datetime and corrected_has_datetime and original != corrected
        )

    def _is_confidence_error(self, original: str, corrected: str) -> bool:
        """Check if this is a confidence calibration error"""
        # This would require confidence scores, simplified for now
        return False

    def _find_common_patterns_in_category(self, errors: List[Dict]) -> List[Dict]:
        """Find common patterns within an error category"""
        try:
            if not errors:
                return []

            # Group by filename patterns
            filename_patterns = defaultdict(int)
            correction_patterns = defaultdict(int)

            for error in errors:
                filename = error.get("filename", "")
                original = error.get("original", "")
                corrected = error.get("corrected", "")

                # Extract filename pattern (bank name)
                for bank in ["sber", "vtb", "tbank", "alfa", "psb", "raiffeisen"]:
                    if bank in filename.lower():
                        filename_patterns[bank] += 1
                        break

                # Track correction patterns
                correction_key = f"{original} -> {corrected}"
                correction_patterns[correction_key] += 1

            # Return top patterns
            top_filename_patterns = sorted(
                filename_patterns.items(), key=lambda x: x[1], reverse=True
            )[:3]
            top_correction_patterns = sorted(
                correction_patterns.items(), key=lambda x: x[1], reverse=True
            )[:3]

            return [
                {"type": "filename_patterns", "patterns": top_filename_patterns},
                {"type": "correction_patterns", "patterns": top_correction_patterns},
            ]

        except Exception as e:
            logger.error(f"Error finding common patterns: {e}")
            return []

    def _find_error_patterns(self, corrections: List[Dict]) -> Dict[str, Any]:
        """Find patterns in errors"""
        try:
            patterns = {
                "temporal_patterns": self._analyze_temporal_patterns(corrections),
                "filename_patterns": self._analyze_filename_patterns(corrections),
                "correction_patterns": self._analyze_correction_patterns(corrections),
                "frequency_patterns": self._analyze_frequency_patterns(corrections),
            }

            return patterns

        except Exception as e:
            logger.error(f"Error finding error patterns: {e}")
            return {}

    def _analyze_temporal_patterns(self, corrections: List[Dict]) -> Dict[str, Any]:
        """Analyze temporal patterns in errors"""
        try:
            # Group by hour of day
            hourly_errors = defaultdict(int)
            daily_errors = defaultdict(int)

            for correction in corrections:
                timestamp = correction.get("timestamp", "")
                if timestamp:
                    try:
                        dt = datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
                        hourly_errors[dt.hour] += 1
                        daily_errors[dt.strftime("%A")] += 1
                    except:
                        continue

            return {
                "hourly_distribution": dict(hourly_errors),
                "daily_distribution": dict(daily_errors),
                "peak_error_hour": (
                    max(hourly_errors.items(), key=lambda x: x[1])[0]
                    if hourly_errors
                    else None
                ),
                "peak_error_day": (
                    max(daily_errors.items(), key=lambda x: x[1])[0]
                    if daily_errors
                    else None
                ),
            }

        except Exception as e:
            logger.error(f"Error analyzing temporal patterns: {e}")
            return {}

    def _analyze_filename_patterns(self, corrections: List[Dict]) -> Dict[str, Any]:
        """Analyze filename patterns in errors"""
        try:
            bank_patterns = defaultdict(int)
            file_extensions = defaultdict(int)

            for correction in corrections:
                filename = correction.get("filename", "").lower()

                # Check for bank patterns
                for bank in ["sber", "vtb", "tbank", "alfa", "psb", "raiffeisen"]:
                    if bank in filename:
                        bank_patterns[bank] += 1
                        break

                # Check file extension
                if filename.endswith(".pdf"):
                    file_extensions["pdf"] += 1

            return {
                "bank_patterns": dict(bank_patterns),
                "file_extensions": dict(file_extensions),
                "most_problematic_bank": (
                    max(bank_patterns.items(), key=lambda x: x[1])[0]
                    if bank_patterns
                    else None
                ),
            }

        except Exception as e:
            logger.error(f"Error analyzing filename patterns: {e}")
            return {}

    def _analyze_correction_patterns(self, corrections: List[Dict]) -> Dict[str, Any]:
        """Analyze correction patterns"""
        try:
            correction_counts = defaultdict(int)
            direction_patterns = defaultdict(int)

            for correction in corrections:
                original = correction.get("original_prediction", "")
                corrected = correction.get("corrected_prediction", "")

                correction_key = f"{original} -> {corrected}"
                correction_counts[correction_key] += 1

                # Track direction (e.g., Unknown -> Specific Bank)
                if original == "Неизвестно" and corrected != "Неизвестно":
                    direction_patterns["unknown_to_specific"] += 1
                elif original != "Неизвестно" and corrected == "Неизвестно":
                    direction_patterns["specific_to_unknown"] += 1
                elif original != "Неизвестно" and corrected != "Неизвестно":
                    direction_patterns["specific_to_specific"] += 1

            return {
                "correction_counts": dict(correction_counts),
                "direction_patterns": dict(direction_patterns),
                "most_common_correction": (
                    max(correction_counts.items(), key=lambda x: x[1])[0]
                    if correction_counts
                    else None
                ),
            }

        except Exception as e:
            logger.error(f"Error analyzing correction patterns: {e}")
            return {}

    def _analyze_frequency_patterns(self, corrections: List[Dict]) -> Dict[str, Any]:
        """Analyze frequency patterns"""
        try:
            # Calculate error rate over time
            if len(corrections) < 2:
                return {}

            # Sort by timestamp
            sorted_corrections = sorted(
                corrections, key=lambda x: x.get("timestamp", "")
            )

            # Calculate daily error rates
            daily_errors = defaultdict(int)
            for correction in sorted_corrections:
                timestamp = correction.get("timestamp", "")
                if timestamp:
                    try:
                        dt = datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
                        daily_errors[dt.strftime("%Y-%m-%d")] += 1
                    except:
                        continue

            return {
                "daily_error_counts": dict(daily_errors),
                "average_errors_per_day": sum(daily_errors.values())
                / max(len(daily_errors), 1),
                "error_trend": (
                    "increasing"
                    if len(daily_errors) > 1
                    and list(daily_errors.values())[-1] > list(daily_errors.values())[0]
                    else "stable"
                ),
            }

        except Exception as e:
            logger.error(f"Error analyzing frequency patterns: {e}")
            return {}

    def _generate_auto_correction_rules(
        self, corrections: List[Dict], patterns: Dict[str, Any]
    ) -> List[Dict]:
        """Generate auto-correction rules based on patterns"""
        try:
            rules = []

            # Rule 1: Common bank corrections
            correction_patterns = patterns.get("correction_patterns", {}).get(
                "correction_counts", {}
            )
            for correction_pattern, count in correction_patterns.items():
                if count >= 3:  # If this correction happens 3+ times
                    original, corrected = correction_pattern.split(" -> ")
                    rules.append(
                        {
                            "type": "bank_correction",
                            "condition": f"predicted_bank == '{original}'",
                            "action": f"correct_to_bank('{corrected}')",
                            "confidence": min(
                                0.9, count / 10.0
                            ),  # Confidence based on frequency
                            "frequency": count,
                            "description": f"Auto-correct {original} to {corrected} (seen {count} times)",
                        }
                    )

            # Rule 2: Filename-based corrections
            filename_patterns = patterns.get("filename_patterns", {}).get(
                "bank_patterns", {}
            )
            for bank_pattern, count in filename_patterns.items():
                if count >= 2:  # If this bank has 2+ errors
                    rules.append(
                        {
                            "type": "filename_based",
                            "condition": f"filename_contains('{bank_pattern}') and predicted_bank == 'Неизвестно'",
                            "action": f"correct_to_bank('{bank_pattern.title()}')",
                            "confidence": 0.7,
                            "frequency": count,
                            "description": f"Auto-correct unknown bank when filename contains {bank_pattern}",
                        }
                    )

            # Rule 3: Confidence-based rules
            rules.append(
                {
                    "type": "confidence_based",
                    "condition": "confidence < 0.3",
                    "action": "request_manual_review()",
                    "confidence": 0.8,
                    "frequency": 0,
                    "description": "Request manual review for low confidence predictions",
                }
            )

            return rules

        except Exception as e:
            logger.error(f"Error generating auto-correction rules: {e}")
            return []

    def _calculate_error_rates(self, corrections: List[Dict]) -> Dict[str, Any]:
        """Calculate error rates and statistics"""
        try:
            if not corrections:
                return {}

            # Calculate basic statistics
            total_corrections = len(corrections)
            negative_rewards = sum(1 for c in corrections if c.get("reward", 0) < 0)
            positive_rewards = sum(1 for c in corrections if c.get("reward", 0) > 0)

            error_rate = (
                (negative_rewards / total_corrections) * 100
                if total_corrections > 0
                else 0
            )

            # Calculate by time period
            recent_corrections = [
                c
                for c in corrections
                if self._is_recent(c.get("timestamp", ""), days=1)
            ]
            recent_error_rate = (
                sum(1 for c in recent_corrections if c.get("reward", 0) < 0)
                / max(len(recent_corrections), 1)
            ) * 100

            return {
                "overall_error_rate": error_rate,
                "recent_error_rate": recent_error_rate,
                "total_corrections": total_corrections,
                "negative_corrections": negative_rewards,
                "positive_corrections": positive_rewards,
                "recent_corrections": len(recent_corrections),
            }

        except Exception as e:
            logger.error(f"Error calculating error rates: {e}")
            return {}

    def _is_recent(self, timestamp: str, days: int = 1) -> bool:
        """Check if timestamp is within specified days"""
        try:
            if not timestamp:
                return False

            dt = datetime.fromisoformat(timestamp.replace("Z", "+00:00"))
            cutoff = datetime.now() - timedelta(days=days)
            return dt >= cutoff

        except:
            return False

    def _generate_recommendations(
        self, error_analysis: Dict[str, Any], patterns: Dict[str, Any]
    ) -> List[str]:
        """Generate recommendations based on error analysis"""
        try:
            recommendations = []

            # Check for high error rates
            if error_analysis:
                for category, stats in error_analysis.items():
                    if stats.get("percentage", 0) > 30:  # More than 30% of errors
                        recommendations.append(
                            f"High error rate in {category}: {stats['percentage']:.1f}% of errors. Consider retraining model."
                        )

            # Check for temporal patterns
            temporal_patterns = patterns.get("temporal_patterns", {})
            if temporal_patterns.get("peak_error_hour") is not None:
                recommendations.append(
                    f"Peak error time: {temporal_patterns['peak_error_hour']}:00. Consider additional validation during this time."
                )

            # Check for problematic banks
            filename_patterns = patterns.get("filename_patterns", {})
            most_problematic = filename_patterns.get("most_problematic_bank")
            if most_problematic:
                recommendations.append(
                    f"Most problematic bank: {most_problematic}. Consider improving detection for this bank."
                )

            # Check for common corrections
            correction_patterns = patterns.get("correction_patterns", {})
            most_common = correction_patterns.get("most_common_correction")
            if most_common:
                recommendations.append(
                    f"Most common correction: {most_common}. Consider implementing auto-correction rule."
                )

            if not recommendations:
                recommendations.append(
                    "No specific recommendations at this time. Error rates appear normal."
                )

            return recommendations

        except Exception as e:
            logger.error(f"Error generating recommendations: {e}")
            return ["Error generating recommendations"]

    def get_error_report(self, days: int = 7) -> Dict[str, Any]:
        """Generate comprehensive error report"""
        try:
            analysis = self.analyze_recent_errors(days=days)

            return {
                "report_generated_at": datetime.utcnow().isoformat(),
                "analysis_period_days": days,
                "summary": {
                    "total_corrections": analysis.get("total_corrections", 0),
                    "error_rate": analysis.get("error_rates", {}).get(
                        "overall_error_rate", 0
                    ),
                    "top_error_category": (
                        max(
                            analysis.get("error_categories", {}).items(),
                            key=lambda x: x[1].get("count", 0),
                        )[0]
                        if analysis.get("error_categories")
                        else None
                    ),
                },
                "detailed_analysis": analysis,
                "action_items": self._generate_action_items(analysis),
            }

        except Exception as e:
            logger.error(f"Error generating error report: {e}")
            return {
                "report_generated_at": datetime.utcnow().isoformat(),
                "error": str(e),
            }

    def _generate_action_items(self, analysis: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Generate actionable items from analysis"""
        try:
            action_items = []

            # High error rate actions
            error_rates = analysis.get("error_rates", {})
            if error_rates.get("overall_error_rate", 0) > 20:
                action_items.append(
                    {
                        "priority": "high",
                        "action": "retrain_models",
                        "description": f"Error rate is {error_rates['overall_error_rate']:.1f}%, above 20% threshold",
                        "estimated_effort": "medium",
                    }
                )

            # Auto-correction rule actions
            auto_rules = analysis.get("auto_correction_rules", [])
            if auto_rules:
                action_items.append(
                    {
                        "priority": "medium",
                        "action": "implement_auto_correction_rules",
                        "description": f"Implement {len(auto_rules)} auto-correction rules",
                        "estimated_effort": "low",
                    }
                )

            # Model bias actions
            error_categories = analysis.get("error_categories", {})
            if error_categories.get("model_bias", {}).get("count", 0) > 5:
                action_items.append(
                    {
                        "priority": "medium",
                        "action": "investigate_model_bias",
                        "description": "Multiple model bias errors detected",
                        "estimated_effort": "high",
                    }
                )

            return action_items

        except Exception as e:
            logger.error(f"Error generating action items: {e}")
            return []


# Global instance
error_analysis = ErrorAnalysisSystem()


def analyze_recent_errors(days: int = 7, limit: int = 100) -> Dict[str, Any]:
    """Analyze recent prediction errors"""
    return error_analysis.analyze_recent_errors(days, limit)


def get_error_report(days: int = 7) -> Dict[str, Any]:
    """Generate comprehensive error report"""
    return error_analysis.get_error_report(days)


if __name__ == "__main__":
    # Test the error analysis system
    logging.basicConfig(level=logging.INFO)

    print("Testing Error Analysis System...")

    # Test error analysis
    analysis = analyze_recent_errors(days=7)
    print(f"Error analysis: {analysis}")

    # Test error report
    report = get_error_report(days=7)
    print(f"Error report: {report}")
