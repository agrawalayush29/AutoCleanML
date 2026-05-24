"""
knowledge_updater.py - Updates knowledge base from feedback
"""
from src.core.logger import logger
from src.feedback.reinforcement_learner import ReinforcementLearner


class KnowledgeUpdater:
    def __init__(self, config: dict, knowledge_base):
        self.config = config
        self.kb = knowledge_base
        self.rl = ReinforcementLearner(config, knowledge_base)

    def update(self, feedback: list):
        if not feedback:
            logger.info("  No feedback to process")
            return
        self.rl.learn(feedback)
        logger.info(f"  Knowledge base updated with {len(feedback)} feedback items")
        summary = self.kb.summary()
        logger.info(f"  KB: {summary['tracked_methods']} tracked methods, "
                    f"{summary['preferred_strategies']} learned preferences")
