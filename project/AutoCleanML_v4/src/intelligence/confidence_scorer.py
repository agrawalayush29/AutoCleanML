"""
confidence_scorer.py - Scores confidence of each cleaning decision (v3.2)

Polars benefits:
  - skew() computed in Rust (faster for large series)
  - drop_nulls() is zero-copy
  - Falls back to pandas if Polars unavailable
"""
import pandas as pd
import numpy as np
from src.core.logger import logger

try:
    import polars as pl
    POLARS_AVAILABLE = True
except ImportError:
    POLARS_AVAILABLE = False

POLARS_NUMERIC_TYPES = (
    pl.Int8, pl.Int16, pl.Int32, pl.Int64,
    pl.UInt8, pl.UInt16, pl.UInt32, pl.UInt64,
    pl.Float32, pl.Float64
) if POLARS_AVAILABLE else ()


class ConfidenceScorer:
    def __init__(self, config: dict):
        self.config = config
        self.use_polars = POLARS_AVAILABLE and config.get("performance", {}).get("use_polars", True)

    def score_imputation(self, series: pd.Series, method: str, meta: dict) -> float:
        """Score confidence that this imputation method is correct."""
        null_pct = meta.get("null_pct", 0) / 100
        non_null = series.dropna()
        n = len(non_null)

        score = 0.9  # Base

        # High missingness reduces confidence
        if null_pct > 0.5:
            score -= 0.4
        elif null_pct > 0.3:
            score -= 0.2
        elif null_pct > 0.1:
            score -= 0.1

        # Low sample size reduces confidence
        if n < 30:
            score -= 0.2
        elif n < 100:
            score -= 0.1

        # Method appropriateness for type — use Polars skew if available
        if meta.get("is_categorical") and method in ("mode",):
            score += 0.1
        elif meta.get("is_numeric") and n > 3:
            skew_val = self._compute_skew(non_null)
            if method == "median" and abs(skew_val) > 1:
                score += 0.1  # Median better for skewed data
            elif method == "mean" and abs(skew_val) <= 1:
                score += 0.1  # Mean better for symmetric data

        return float(min(1.0, max(0.0, score)))

    def _compute_skew(self, series: pd.Series) -> float:
        """Compute skewness using Polars if available (faster for large series)."""
        if self.use_polars and len(series) > 1000:
            try:
                pl_series = pl.Series(series.values)
                skew_val = pl_series.skew()
                return float(skew_val) if skew_val is not None else 0.0
            except Exception:
                pass
        try:
            return float(series.skew())
        except Exception:
            return 0.0

    def score_outlier_removal(self, series: pd.Series, n_outliers: int, meta: dict) -> float:
        """Score confidence that flagged values are genuine outliers."""
        n_total = len(series.dropna())
        if n_total == 0:
            return 0.0

        outlier_ratio = n_outliers / n_total
        score = 0.9

        if outlier_ratio > 0.10:
            score -= 0.5
        elif outlier_ratio > 0.05:
            score -= 0.3

        if meta.get("domain_bounds"):
            score += 0.1

        return float(min(1.0, max(0.0, score)))

    def score_drop_column(self, null_pct: float, unique_count: int) -> float:
        """Score confidence that dropping a column is safe."""
        score = null_pct / 100
        if unique_count == 1:
            score = 1.0  # Constant column — always safe to drop
        return float(min(1.0, max(0.0, score)))
