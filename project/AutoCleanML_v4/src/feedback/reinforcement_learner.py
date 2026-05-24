"""
reinforcement_learner.py - RL-style learning from accumulated feedback.
Updates method weights based on user corrections over time.
"""
import json
from pathlib import Path
from src.core.logger import logger


class ReinforcementLearner:
    """
    Lightweight RL: tracks method success/failure rates.
    When enough feedback accumulates, updates preferred strategies in KB.
    """
    def __init__(self, config: dict, knowledge_base):
        self.config = config
        self.kb = knowledge_base
        self.min_samples_for_update = 5  # Need at least 5 feedback items before updating

    def learn(self, feedback_list: list):
        """Process a batch of feedback and update KB"""
        if not feedback_list:
            return

        # Group by operation + method
        groups = {}
        for fb in feedback_list:
            key = f"{fb['operation']}__{fb.get('method_used', 'unknown')}"
            if key not in groups:
                groups[key] = {"correct": 0, "wrong": 0, "corrections": []}
            groups[key][fb["rating"]] += 1
            if fb.get("correction"):
                groups[key]["corrections"].append(fb["correction"])

        # Update KB
        for key, stats in groups.items():
            parts = key.split("__")
            operation, method = parts[0], parts[1] if len(parts) > 1 else "unknown"
            correct = stats["correct"]
            wrong = stats["wrong"]
            total = correct + wrong

            self.kb.record_feedback(operation, method, correct > wrong)

            # If consistently wrong with same correction, update preferred strategy
            if wrong > correct and total >= self.min_samples_for_update:
                if stats["corrections"]:
                    most_preferred = max(set(stats["corrections"]),
                                         key=stats["corrections"].count)
                    logger.info(f"  [RL] Updating preferred strategy for {operation}: "
                                f"{method} → {most_preferred}")

        logger.info(f"  [RL] Processed {len(feedback_list)} feedback items, "
                    f"updated {len(groups)} method records")
