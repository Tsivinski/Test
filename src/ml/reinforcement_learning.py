"""
Reinforcement Learning System for PDF Check Authentication

This module implements RL-based learning from user corrections and feedback
to improve prediction strategies over time.
"""

import json
import logging
import os
import pickle
from datetime import datetime
from typing import Any, Dict, List, Optional, Tuple

import numpy as np

from src.config import ENABLE_RL, RL_DISCOUNT_FACTOR, RL_LEARNING_RATE
from src.db import get_recent_corrections, log_correction_event

logger = logging.getLogger(__name__)


class ReinforcementLearner:
    """Reinforcement learning system for adaptive prediction strategies"""

    def __init__(self):
        self.enabled = ENABLE_RL
        self.learning_rate = RL_LEARNING_RATE
        self.discount_factor = RL_DISCOUNT_FACTOR

        # Q-table for state-action values
        self.q_table = {}

        # State and action spaces
        self.state_features = [
            "bank_confidence",
            "amount_confidence",
            "visual_strength",
            "text_strength",
            "ml_confidence",
            "rules_confidence",
        ]

        self.actions = [
            "accept_prediction",
            "request_review",
            "use_visual_bias",
            "use_text_bias",
            "use_ml_bias",
            "use_rules_bias",
        ]

        # Policy parameters
        self.epsilon = 0.1  # Exploration rate
        self.epsilon_decay = 0.995
        self.epsilon_min = 0.01

        # Load existing Q-table if available
        self._load_q_table()

        logger.info(
            f"Reinforcement Learning System initialized. Enabled: {self.enabled}"
        )
        logger.info(f"Q-table size: {len(self.q_table)}")

    def _load_q_table(self):
        """Load Q-table from file"""
        try:
            q_table_file = "models/q_table.pkl"
            if os.path.exists(q_table_file):
                with open(q_table_file, "rb") as f:
                    self.q_table = pickle.load(f)
                logger.info(f"Loaded Q-table with {len(self.q_table)} entries")
            else:
                self.q_table = {}
                logger.info("No existing Q-table found, starting fresh")
        except Exception as e:
            logger.error(f"Error loading Q-table: {e}")
            self.q_table = {}

    def _save_q_table(self):
        """Save Q-table to file"""
        try:
            os.makedirs("models", exist_ok=True)
            q_table_file = "models/q_table.pkl"
            with open(q_table_file, "wb") as f:
                pickle.dump(self.q_table, f)
            logger.info(f"Saved Q-table with {len(self.q_table)} entries")
        except Exception as e:
            logger.error(f"Error saving Q-table: {e}")

    def _encode_state(self, features: Dict[str, Any]) -> str:
        """Encode state features into a discrete state key"""
        try:
            state_vector = []

            # Extract state features
            for feature in self.state_features:
                value = features.get(feature, 0.0)
                # Discretize continuous values
                if isinstance(value, (int, float)):
                    # Bin into 5 levels: 0-0.2, 0.2-0.4, 0.4-0.6, 0.6-0.8, 0.8-1.0
                    bin_value = min(4, int(value * 5))
                    state_vector.append(str(bin_value))
                else:
                    state_vector.append("0")

            return "_".join(state_vector)

        except Exception as e:
            logger.error(f"Error encoding state: {e}")
            return "0_0_0_0_0_0"  # Default state

    def _select_action(self, state: str, available_actions: List[str] = None) -> str:
        """Select action using epsilon-greedy policy"""
        try:
            if available_actions is None:
                available_actions = self.actions

            # Epsilon-greedy action selection
            if np.random.random() < self.epsilon:
                # Explore: random action
                return np.random.choice(available_actions)
            else:
                # Exploit: best action
                state_actions = {
                    action: self.q_table.get(f"{state}_{action}", 0.0)
                    for action in available_actions
                }
                return max(state_actions.items(), key=lambda x: x[1])[0]

        except Exception as e:
            logger.error(f"Error selecting action: {e}")
            return "accept_prediction"  # Default action

    def _calculate_reward(
        self,
        original_prediction: str,
        corrected_prediction: str,
        action: str,
        confidence: float,
    ) -> float:
        """Calculate reward based on prediction correctness and action taken"""
        try:
            # Base reward: +1 for correct, -1 for incorrect
            is_correct = original_prediction == corrected_prediction
            base_reward = 1.0 if is_correct else -1.0

            # Action-specific rewards
            action_rewards = {
                "accept_prediction": 0.0,  # Neutral
                "request_review": 0.5,  # Positive for being cautious
                "use_visual_bias": 0.2,  # Small positive
                "use_text_bias": 0.2,  # Small positive
                "use_ml_bias": 0.2,  # Small positive
                "use_rules_bias": 0.2,  # Small positive
            }

            action_reward = action_rewards.get(action, 0.0)

            # Confidence bonus/penalty
            confidence_factor = confidence if is_correct else (1.0 - confidence)

            # Total reward
            total_reward = base_reward + action_reward + (confidence_factor * 0.1)

            return total_reward

        except Exception as e:
            logger.error(f"Error calculating reward: {e}")
            return 0.0

    def _update_q_value(
        self, state: str, action: str, reward: float, next_state: str = None
    ):
        """Update Q-value using Q-learning"""
        try:
            state_action_key = f"{state}_{action}"

            # Get current Q-value
            current_q = self.q_table.get(state_action_key, 0.0)

            # Get max Q-value for next state
            if next_state:
                next_state_actions = {
                    action: self.q_table.get(f"{next_state}_{action}", 0.0)
                    for action in self.actions
                }
                max_next_q = (
                    max(next_state_actions.values()) if next_state_actions else 0.0
                )
            else:
                max_next_q = 0.0

            # Q-learning update
            new_q = current_q + self.learning_rate * (
                reward + self.discount_factor * max_next_q - current_q
            )

            # Update Q-table
            self.q_table[state_action_key] = new_q

            # Decay epsilon
            self.epsilon = max(self.epsilon_min, self.epsilon * self.epsilon_decay)

        except Exception as e:
            logger.error(f"Error updating Q-value: {e}")

    def learn_from_correction(
        self,
        check_id: int,
        original_prediction: str,
        corrected_prediction: str,
        features: Dict[str, Any],
        action_taken: str = "accept_prediction",
    ) -> Dict[str, Any]:
        """Learn from a user correction"""
        if not self.enabled:
            return {"status": "disabled", "message": "RL system is disabled"}

        try:
            # Encode state
            state = self._encode_state(features)

            # Calculate reward
            confidence = features.get("confidence", 0.5)
            reward = self._calculate_reward(
                original_prediction, corrected_prediction, action_taken, confidence
            )

            # Update Q-value
            self._update_q_value(state, action_taken, reward)

            # Log correction event
            log_correction_event(
                check_id=check_id,
                original_prediction=original_prediction,
                corrected_prediction=corrected_prediction,
                reward=int(reward * 100),  # Scale for storage
            )

            # Save Q-table periodically
            if len(self.q_table) % 10 == 0:
                self._save_q_table()

            return {
                "status": "learned",
                "state": state,
                "action": action_taken,
                "reward": reward,
                "q_value": self.q_table.get(f"{state}_{action_taken}", 0.0),
                "epsilon": self.epsilon,
            }

        except Exception as e:
            logger.error(f"Error learning from correction: {e}")
            return {"status": "error", "message": str(e)}

    def get_action_recommendation(self, features: Dict[str, Any]) -> Dict[str, Any]:
        """Get recommended action for given features"""
        if not self.enabled:
            return {
                "action": "accept_prediction",
                "confidence": 0.5,
                "reason": "RL disabled",
            }

        try:
            # Encode state
            state = self._encode_state(features)

            # Get available actions (could be filtered based on context)
            available_actions = self.actions

            # Select action
            recommended_action = self._select_action(state, available_actions)

            # Get Q-value for recommended action
            q_value = self.q_table.get(f"{state}_{recommended_action}", 0.0)

            # Calculate confidence based on Q-value
            confidence = min(1.0, max(0.0, (q_value + 1.0) / 2.0))  # Normalize to 0-1

            return {
                "action": recommended_action,
                "confidence": confidence,
                "q_value": q_value,
                "state": state,
                "epsilon": self.epsilon,
                "available_actions": available_actions,
            }

        except Exception as e:
            logger.error(f"Error getting action recommendation: {e}")
            return {
                "action": "accept_prediction",
                "confidence": 0.5,
                "reason": f"Error: {e}",
            }

    def batch_learn_from_history(self, limit: int = 100) -> Dict[str, Any]:
        """Learn from historical correction events"""
        if not self.enabled:
            return {"status": "disabled", "message": "RL system is disabled"}

        try:
            # Get recent corrections
            corrections = get_recent_corrections(limit=limit)

            if not corrections:
                return {"status": "no_data", "message": "No correction history found"}

            learned_count = 0
            total_reward = 0.0

            for correction in corrections:
                # Extract features (simplified for historical data)
                features = {
                    "bank_confidence": 0.5,  # Default values for historical data
                    "amount_confidence": 0.5,
                    "visual_strength": 0.5,
                    "text_strength": 0.5,
                    "ml_confidence": 0.5,
                    "rules_confidence": 0.5,
                    "confidence": 0.5,
                }

                # Learn from correction
                result = self.learn_from_correction(
                    check_id=correction["check_id"],
                    original_prediction=correction["original_prediction"],
                    corrected_prediction=correction["corrected_prediction"],
                    features=features,
                    action_taken="accept_prediction",  # Default for historical data
                )

                if result["status"] == "learned":
                    learned_count += 1
                    total_reward += result["reward"]

            # Save Q-table after batch learning
            self._save_q_table()

            return {
                "status": "batch_learned",
                "learned_count": learned_count,
                "total_corrections": len(corrections),
                "average_reward": total_reward / max(learned_count, 1),
                "q_table_size": len(self.q_table),
                "epsilon": self.epsilon,
            }

        except Exception as e:
            logger.error(f"Error in batch learning: {e}")
            return {"status": "error", "message": str(e)}

    def get_policy_statistics(self) -> Dict[str, Any]:
        """Get statistics about the learned policy"""
        try:
            if not self.q_table:
                return {
                    "q_table_size": 0,
                    "epsilon": self.epsilon,
                    "average_q_value": 0.0,
                    "action_distribution": {},
                    "top_states": [],
                }

            # Calculate statistics
            q_values = list(self.q_table.values())
            average_q_value = np.mean(q_values) if q_values else 0.0

            # Action distribution
            action_counts = {}
            for key in self.q_table.keys():
                action = key.split("_")[-1]
                action_counts[action] = action_counts.get(action, 0) + 1

            # Top states by Q-value
            top_states = sorted(self.q_table.items(), key=lambda x: x[1], reverse=True)[
                :10
            ]

            return {
                "q_table_size": len(self.q_table),
                "epsilon": self.epsilon,
                "average_q_value": average_q_value,
                "action_distribution": action_counts,
                "top_states": top_states,
                "learning_rate": self.learning_rate,
                "discount_factor": self.discount_factor,
            }

        except Exception as e:
            logger.error(f"Error getting policy statistics: {e}")
            return {"error": str(e)}

    def reset_policy(self):
        """Reset the learned policy"""
        self.q_table = {}
        self.epsilon = 0.1
        self._save_q_table()
        logger.info("RL policy reset")


# Global instance
reinforcement_learner = ReinforcementLearner()


def learn_from_correction(
    check_id: int,
    original_prediction: str,
    corrected_prediction: str,
    features: Dict[str, Any],
    action_taken: str = "accept_prediction",
) -> Dict[str, Any]:
    """Learn from a user correction"""
    return reinforcement_learner.learn_from_correction(
        check_id, original_prediction, corrected_prediction, features, action_taken
    )


def get_action_recommendation(features: Dict[str, Any]) -> Dict[str, Any]:
    """Get recommended action for given features"""
    return reinforcement_learner.get_action_recommendation(features)


def batch_learn_from_history(limit: int = 100) -> Dict[str, Any]:
    """Learn from historical correction events"""
    return reinforcement_learner.batch_learn_from_history(limit)


def get_policy_statistics() -> Dict[str, Any]:
    """Get RL policy statistics"""
    return reinforcement_learner.get_policy_statistics()


def reset_rl_policy():
    """Reset the RL policy"""
    reinforcement_learner.reset_policy()


if __name__ == "__main__":
    # Test the reinforcement learning system
    logging.basicConfig(level=logging.INFO)

    print("Testing Reinforcement Learning System...")

    # Test features
    test_features = {
        "bank_confidence": 0.8,
        "amount_confidence": 0.9,
        "visual_strength": 0.7,
        "text_strength": 0.6,
        "ml_confidence": 0.85,
        "rules_confidence": 0.5,
        "confidence": 0.8,
    }

    # Test action recommendation
    recommendation = get_action_recommendation(test_features)
    print(f"Action recommendation: {recommendation}")

    # Test learning from correction
    learning_result = learn_from_correction(
        check_id=1,
        original_prediction="Сбербанк",
        corrected_prediction="ВТБ",
        features=test_features,
        action_taken="accept_prediction",
    )
    print(f"Learning result: {learning_result}")

    # Test policy statistics
    stats = get_policy_statistics()
    print(f"Policy statistics: {stats}")
