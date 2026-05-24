"""
constraint_learner.py - Learns logical constraints from data patterns (v3.2)

Polars benefits:
  - quantile() computed in Rust (faster for large series)
  - unique() for categorical enum extraction
  - drop_nulls() is zero-copy
  - Falls back to pandas if Polars unavailable
"""
import pandas as pd
import numpy as np
import json
from pathlib import Path
from src.core.logger import logger

try:
    import polars as pl
    POLARS_AVAILABLE = True
except ImportError:
    POLARS_AVAILABLE = False

RULES_PATH = Path(__file__).parent.parent.parent / "config" / "domain_rules.json"

POLARS_NUMERIC_TYPES = (
    pl.Int8, pl.Int16, pl.Int32, pl.Int64,
    pl.UInt8, pl.UInt16, pl.UInt32, pl.UInt64,
    pl.Float32, pl.Float64
) if POLARS_AVAILABLE else ()


class ConstraintLearner:
    def __init__(self, config: dict, knowledge_base):
        self.config = config
        self.kb = knowledge_base
        self.use_polars = POLARS_AVAILABLE and config.get("performance", {}).get("use_polars", True)
        self._load_domain_bounds()

    def _load_domain_bounds(self):
        try:
            with open(RULES_PATH) as f:
                self.domain_bounds = json.load(f).get("domain_bounds", {})
        except Exception:
            self.domain_bounds = {}

    def learn(self, df: pd.DataFrame, col_meta: dict, profile: dict) -> dict:
        """Returns constraints dict: {col: {min, max, valid_values, null_ok, ...}}"""
        constraints = {}

        if self.use_polars:
            constraints = self._learn_polars(df, col_meta, profile)
        else:
            for col in df.columns:
                meta = col_meta.get(col, {})
                c = self._learn_column_pandas(
                    df[col], col, meta, profile.get("stats", {}).get(col, {})
                )
                constraints[col] = c

        self._log_constraints_summary(constraints)
        return constraints

    def _learn_polars(self, df: pd.DataFrame, col_meta: dict, profile: dict) -> dict:
        """
        Use Polars for fast quantile computation across all columns in one pass.
        """
        try:
            df_pl = pl.from_pandas(df)
            constraints = {}

            for col in df_pl.columns:
                meta = col_meta.get(col, {})
                stats = profile.get("stats", {}).get(col, {})
                series = df_pl[col]

                c = {
                    "col": col,
                    "null_ok": meta.get("null_pct", 0) > 0,
                    "min": None,
                    "max": None,
                    "valid_values": None,
                    "source": "learned",
                }

                sem_type = meta.get("semantic_type", "unknown")
                col_lower = col.lower()

                # Priority 1: Knowledge base override
                kb_override = self.kb.get_domain_override(sem_type)
                if kb_override:
                    c["min"], c["max"] = kb_override
                    c["source"] = "knowledge_base"
                    constraints[col] = c
                    continue

                # Priority 2: Domain rules from config
                matched = False
                for key, bounds in self.domain_bounds.items():
                    if key == sem_type or key in col_lower:
                        c["min"], c["max"] = bounds
                        c["source"] = "domain_rules"
                        matched = True
                        break

                if matched:
                    constraints[col] = c
                    continue

                # Priority 3: Data-driven using Polars quantile (Rust-computed)
                if meta.get("is_numeric") and series.dtype in POLARS_NUMERIC_TYPES:
                    non_null = series.drop_nulls()
                    if len(non_null) > 10:
                        q01 = float(non_null.quantile(0.01, interpolation="nearest"))
                        q99 = float(non_null.quantile(0.99, interpolation="nearest"))
                        spread = q99 - q01
                        if spread > 0:
                            c["min"] = q01 - 0.5 * spread
                            c["max"] = q99 + 0.5 * spread
                            c["source"] = "data_driven"

                # Priority 4: Valid values for categoricals (Polars unique is O(n))
                if meta.get("is_categorical") and not meta.get("is_id"):
                    non_null = series.drop_nulls()
                    unique_vals = non_null.unique().to_list()
                    if len(unique_vals) <= 50:
                        c["valid_values"] = [str(v) for v in unique_vals]
                        c["source"] = "categorical_enum"

                constraints[col] = c

            return constraints

        except Exception as e:
            logger.warning(f"  Polars constraint learning failed ({e}), using pandas")
            constraints = {}
            for col in df.columns:
                meta = col_meta.get(col, {})
                c = self._learn_column_pandas(
                    df[col], col, meta, profile.get("stats", {}).get(col, {})
                )
                constraints[col] = c
            return constraints

    def _learn_column_pandas(self, series: pd.Series, col_name: str,
                              meta: dict, stat: dict) -> dict:
        c = {
            "col": col_name,
            "null_ok": meta.get("null_pct", 0) > 0,
            "min": None,
            "max": None,
            "valid_values": None,
            "source": "learned",
        }

        sem_type = meta.get("semantic_type", "unknown")
        col_lower = col_name.lower()

        kb_override = self.kb.get_domain_override(sem_type)
        if kb_override:
            c["min"], c["max"] = kb_override
            c["source"] = "knowledge_base"
            return c

        for key, bounds in self.domain_bounds.items():
            if key == sem_type or key in col_lower:
                c["min"], c["max"] = bounds
                c["source"] = "domain_rules"
                return c

        if meta.get("is_numeric") and pd.api.types.is_numeric_dtype(series):
            non_null = series.dropna()
            if len(non_null) > 10:
                q01 = float(non_null.quantile(0.01))
                q99 = float(non_null.quantile(0.99))
                spread = q99 - q01
                if spread > 0:
                    c["min"] = q01 - 0.5 * spread
                    c["max"] = q99 + 0.5 * spread
                    c["source"] = "data_driven"

        if meta.get("is_categorical") and not meta.get("is_id"):
            non_null = series.dropna()
            unique_vals = non_null.unique().tolist()
            if len(unique_vals) <= 50:
                c["valid_values"] = [str(v) for v in unique_vals]
                c["source"] = "categorical_enum"

        return c

    def _log_constraints_summary(self, constraints: dict):
        domain_constrained = sum(1 for c in constraints.values() if c.get("min") is not None)
        cat_constrained = sum(1 for c in constraints.values() if c.get("valid_values") is not None)
        logger.info(f"  Constraints: {domain_constrained} numeric bounds, {cat_constrained} categorical enums")
