"""
strategy_selector.py - Selects the optimal cleaning strategy for each column.
This is the core decision-making module — the "brain" of AutoCleanML.

Decision hierarchy:
  1. User-specified config overrides
  2. Knowledge base learned preferences
  3. LLM suggestion (if available)
  4. Statistical heuristics
  5. Fallback defaults
"""
import pandas as pd
import numpy as np
from src.core.logger import logger


class StrategySelector:
    def __init__(self, config: dict, knowledge_base, confidence_scorer):
        self.config = config
        self.kb = knowledge_base
        self.scorer = confidence_scorer
        self.conf_threshold = config.get("intelligence", {}).get("confidence_threshold", 0.70)

    def select_all(self, df: pd.DataFrame, col_meta: dict,
                   constraints: dict, profile: dict) -> dict:
        """Returns {col: {imputation, outlier, encode, drop_if_missing_pct, ...}}"""
        strategies = {}
        for col in df.columns:
            meta = col_meta.get(col, {})
            con = constraints.get(col, {})
            stats = profile.get("stats", {}).get(col, {})
            strategies[col] = self._select_for_column(df[col], col, meta, con, stats)
        return strategies

    def _select_for_column(self, series: pd.Series, col: str,
                            meta: dict, constraints: dict, stats: dict) -> dict:
        strategy = {
            "imputation":      self._select_imputation(series, col, meta, stats),
            "outlier":         self._select_outlier(series, col, meta, constraints),
            "encoding":        self._select_encoding(col, meta),
            "drop_threshold":  self.config.get("transformation", {}).get("missing_col_threshold", 0.60),
            "confidence":      {},
        }

        # Attach confidence scores
        strategy["confidence"]["imputation"] = self.scorer.score_imputation(
            series, strategy["imputation"], meta
        )
        strategy["confidence"]["outlier"] = self.scorer.score_outlier_removal(
            series, 0, meta  # 0 outliers placeholder; updated during processing
        )

        return strategy

    def _select_imputation(self, series: pd.Series, col: str, meta: dict, stats: dict) -> str:
        sem_type = meta.get("semantic_type", "unknown")
        null_pct = meta.get("null_pct", 0)

        # Check knowledge base for learned preference
        kb_pref = self.kb.get_preferred_strategy(sem_type)
        if kb_pref:
            return kb_pref

        # Config override
        cfg_strategy = self.config.get("transformation", {}).get("impute_strategy", "intelligent")
        if cfg_strategy != "intelligent":
            return cfg_strategy

        # Empty / ID / boolean
        if sem_type == "empty":    return "drop_col"
        if meta.get("is_id"):      return "leave"
        if meta.get("is_boolean"): return "mode"

        # Datetime
        if meta.get("is_datetime"): return "median_datetime"

        # Categorical
        if meta.get("is_categorical") or sem_type in ("category", "gender"):
            return "mode"

        # Numeric: choose mean vs median based on skew
        if meta.get("is_numeric") and pd.api.types.is_numeric_dtype(series):
            non_null = series.dropna()
            if len(non_null) > 10:
                skew = abs(non_null.skew())
                if skew > 1.0:
                    return "median"   # Skewed → median
                else:
                    return "mean"     # Normal-ish → mean
            return "median"           # Small sample → safe choice

        # Text
        if meta.get("is_text"):
            return "mode" if null_pct < 30 else "drop_row"

        return "mode"  # Catch-all

    def _select_outlier(self, series: pd.Series, col: str, meta: dict, constraints: dict) -> str:
        """Returns strategy: cap | remove | flag | skip"""
        if not meta.get("is_numeric"):
            return "skip"
        if meta.get("is_id"):
            return "skip"
        if not pd.api.types.is_numeric_dtype(series):
            return "skip"

        cfg = self.config.get("transformation", {}).get("outlier_strategy", "cap")

        # If domain bounds known — trust them more
        if constraints.get("min") is not None or constraints.get("max") is not None:
            return "cap_with_domain"

        return cfg  # cap | remove | flag

    def _select_encoding(self, col: str, meta: dict) -> str:
        """Returns encoding strategy for categoricals"""
        if not meta.get("is_categorical"):
            return "skip"

        n_unique = meta.get("unique_count", 999)
        max_ohe = self.config.get("semantic", {}).get("max_cardinality_ohe", 10)
        max_label = self.config.get("semantic", {}).get("max_cardinality_label", 50)

        if meta.get("is_boolean") or n_unique == 2:
            return "binary"
        elif n_unique <= max_ohe:
            return "onehot"
        elif n_unique <= max_label:
            return "label"
        else:
            return "frequency"
