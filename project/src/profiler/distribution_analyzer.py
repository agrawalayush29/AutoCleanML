"""
distribution_analyzer.py - Native Polars distribution analysis. (v4)
No from_pandas/to_pandas. series.to_numpy() used only for scipy (unavoidable).
"""
import numpy as np
import polars as pl
from scipy import stats as scipy_stats
from src.core.logger import logger

NUMERIC_DTYPES = (
    pl.Int8, pl.Int16, pl.Int32, pl.Int64,
    pl.UInt8, pl.UInt16, pl.UInt32, pl.UInt64,
    pl.Float32, pl.Float64,
)


class DistributionAnalyzer:
    def __init__(self, config: dict):
        self.config = config

    def analyze(self, lf: "pl.LazyFrame | pl.DataFrame") -> dict:
        try:
            df = lf.collect() if isinstance(lf, pl.LazyFrame) else lf
            return self._analyze(df)
        except Exception as e:
            logger.warning(f"  DistributionAnalyzer failed: {e}")
            return {}

    def _analyze(self, df: pl.DataFrame) -> dict:
        results = {}
        for col in df.columns:
            if df[col].dtype not in NUMERIC_DTYPES:
                continue
            series = df[col].drop_nulls()
            if len(series) < 10:
                continue

            skew = float(series.skew() or 0.0)
            kurt = float(series.kurtosis() or 0.0)

            # scipy still needs ndarray — to_numpy() is zero-copy for contiguous data
            arr = series.to_numpy()
            p_val = _normality_test(arr)

            results[col] = {
                "shape":            _classify_shape(skew),
                "normality_pvalue": p_val,
                "is_likely_normal": p_val > 0.05,
                "skew":             round(skew, 4),
                "kurtosis":         round(kurt, 4),
            }
        return results


def _classify_shape(skew: float) -> str:
    if abs(skew) < 0.5:   return "symmetric"
    if skew > 0.5:        return "right_skewed"
    return "left_skewed"


def _normality_test(arr: np.ndarray) -> float:
    try:
        sample = arr[:5000]
        if len(sample) <= 5000:
            _, p = scipy_stats.shapiro(sample)
        else:
            _, p = scipy_stats.normaltest(sample)
        return float(p)
    except Exception:
        return 0.0
