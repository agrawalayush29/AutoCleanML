"""
llm_enhancer.py - LLM-based semantic enhancement via Ollama (v4)

v4 changes:
  - Now uses models/llm/model_manager.LLMModelManager for ALL Ollama calls.
  - Removes duplicated subprocess logic -- delegates entirely to LLMModelManager.
  - Adds suggest_strategy() wired to strategy_selector.
  - Adds status_report() so the UI can show LLM readiness.
"""
from src.core.logger import logger


class LLMEnhancer:
    def __init__(self, config: dict):
        self.config = config
        self._manager = None
        self.available = False
        self._init_manager()

    def _init_manager(self):
        """Initialise via LLMModelManager (models/llm/model_manager.py)."""
        try:
            from models.llm.model_manager import LLMModelManager
            self._manager = LLMModelManager(self.config)
            self.available = self._manager.is_ollama_available()
            if self.available:
                logger.info(
                    f"  [LLM] Ollama ready -- model: {self._manager.model_name}"
                )
            else:
                logger.info("  [LLM] Ollama not found -- heuristic-only mode")
        except Exception as e:
            logger.debug(f"  [LLM] Manager init failed: {e}")
            self.available = False

    # ── Public API ────────────────────────────────────────────────────

    def enhance(self, df, column_meta: dict, profile: dict) -> dict:
        """Enrich column metadata with LLM-generated descriptions."""
        if not self.available:
            return column_meta
        for col, meta in column_meta.items():
            if meta.get("semantic_type") in ("unknown", "text"):
                sample = profile.get("stats", {}).get(col, {}).get("sample_values", [])
                desc = self._ask_purpose(col, sample)
                if desc:
                    meta["llm_description"] = desc
        return column_meta

    def suggest_strategy(self, col_name: str, sem_type: str, null_pct: float) -> str:
        """
        Ask the LLM for the best imputation strategy for this column.
        Returns one of: mean / median / mode / drop  (or '' on failure).
        """
        if not self.available:
            return ""
        prompt = (
            f"Column '{col_name}' (semantic type: {sem_type}) has {null_pct:.1f}% missing values. "
            f"What is the best imputation strategy? "
            f"Answer in exactly one word: mean, median, mode, or drop."
        )
        raw = self._manager.infer(prompt)
        if raw:
            word = raw.strip().lower().split()[0]
            if word in ("mean", "median", "mode", "drop"):
                logger.info(f"  [LLM] Strategy for '{col_name}': {word}")
                return word
        return ""

    def status_report(self) -> dict:
        """Return LLM readiness info for UI display."""
        if self._manager:
            return self._manager.status_report()
        return {"ollama_installed": False, "model_pulled": False, "ready": False}

    # ── Private helpers ───────────────────────────────────────────────

    def _ask_purpose(self, col_name: str, sample_values: list) -> str:
        prompt = (
            f"CSV column '{col_name}' contains sample values: {sample_values[:5]}. "
            f"In one sentence, what does this column represent?"
        )
        return self._manager.infer(prompt) if self._manager else ""
