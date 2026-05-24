"""
knowledge_base.py - Domain knowledge storage, retrieval, and updates.
Stores learned rules, method success rates, and domain constraints.
"""
import json
from pathlib import Path
from datetime import datetime
from src.core.logger import logger

KB_PATH = Path(__file__).parent.parent.parent / "data" / "knowledge_base" / "knowledge_base.json"


class KnowledgeBase:
    def __init__(self, config: dict):
        self.config = config
        KB_PATH.parent.mkdir(parents=True, exist_ok=True)
        self.data = self._load()

    def _load(self) -> dict:
        if KB_PATH.exists():
            try:
                with open(KB_PATH) as f:
                    return json.load(f)
            except Exception:
                pass
        return {
            "method_success_rates": {},   # {operation_method_key: {correct, wrong, total}}
            "domain_overrides": {},        # {col_semantic_type: {min, max}}
            "preferred_strategies": {},    # {semantic_type: preferred_method}
            "column_patterns": [],         # Learned column-type associations
            "last_updated": None,
        }

    def save(self):
        self.data["last_updated"] = datetime.now().isoformat()
        with open(KB_PATH, "w") as f:
            json.dump(self.data, f, indent=2, default=str)

    def get_success_rate(self, operation: str, method: str) -> float:
        key = f"{operation}__{method}"
        rec = self.data["method_success_rates"].get(key, {})
        total = rec.get("correct", 0) + rec.get("wrong", 0)
        return rec.get("correct", 0) / total if total > 0 else 0.5

    def record_feedback(self, operation: str, method: str, correct: bool):
        key = f"{operation}__{method}"
        if key not in self.data["method_success_rates"]:
            self.data["method_success_rates"][key] = {"correct": 0, "wrong": 0}
        field = "correct" if correct else "wrong"
        self.data["method_success_rates"][key][field] += 1
        self.save()

    def get_preferred_strategy(self, semantic_type: str) -> str:
        return self.data["preferred_strategies"].get(semantic_type)

    def set_preferred_strategy(self, semantic_type: str, method: str):
        self.data["preferred_strategies"][semantic_type] = method
        self.save()

    def get_domain_override(self, semantic_type: str) -> list:
        return self.data["domain_overrides"].get(semantic_type)

    def set_domain_override(self, semantic_type: str, bounds: list):
        self.data["domain_overrides"][semantic_type] = bounds
        self.save()

    def summary(self) -> dict:
        total_methods = len(self.data["method_success_rates"])
        return {
            "tracked_methods": total_methods,
            "preferred_strategies": len(self.data["preferred_strategies"]),
            "domain_overrides": len(self.data["domain_overrides"]),
            "last_updated": self.data.get("last_updated"),
        }
