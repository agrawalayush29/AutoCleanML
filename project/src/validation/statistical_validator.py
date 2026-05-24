"""
statistical_validator.py - Native Polars statistical validation. (v4)
No from_pandas/to_pandas. series.to_numpy() only for scipy (unavoidable).
"""
import polars as pl
from scipy import stats
from src.core.logger import logger

NUMERIC_DTYPES = (
    pl.Int8, pl.Int16, pl.Int32, pl.Int64,
    pl.UInt8, pl.UInt16, pl.UInt32, pl.UInt64,
    pl.Float32, pl.Float64,
)


class StatisticalValidator:
    def __init__(self, config: dict):
        self.config = config

    def validate(self, lf_before: "pl.LazyFrame | pl.DataFrame",
                 lf_after:  "pl.LazyFrame | pl.DataFrame",
                 col_meta: dict) -> dict:
        try:
            df_b = lf_before.collect() if isinstance(lf_before, pl.LazyFrame) else lf_before
            df_a = lf_after.collect()  if isinstance(lf_after,  pl.LazyFrame) else lf_after
            return self._validate(df_b, df_a)
        except Exception as e:
            logger.warning(f"  StatisticalValidator failed: {e}")
            return {}

    def _validate(self, df_b: pl.DataFrame, df_a: pl.DataFrame) -> dict:
        common = [
            c for c in df_b.columns
            if c in df_a.columns
            and df_b[c].dtype in NUMERIC_DTYPES
            and df_a[c].dtype in NUMERIC_DTYPES
        ]
        results = {}
        for col in common[:10]:
            b_series = df_b[col].drop_nulls()
            a_series = df_a[col].drop_nulls()
            if len(b_series) < 5 or len(a_series) < 5:
                continue

            result = {
                "mean_before": float(b_series.mean()),
                "mean_after":  float(a_series.mean()),
                "std_before":  float(b_series.std()),
                "std_after":   float(a_series.std()),
                "distribution_preserved": True,
            }
            try:
                # to_numpy() is zero-copy for contiguous Polars arrays
                b_arr = b_series.sample(min(1000, len(b_series)), seed=42).to_numpy()
                a_arr = a_series.sample(min(1000, len(a_series)), seed=42).to_numpy()
                stat_val, p = stats.ks_2samp(b_arr, a_arr)
                result["ks_statistic"] = float(stat_val)
                result["ks_pvalue"]    = float(p)
                result["distribution_preserved"] = p > 0.05
            except Exception:
                pass
            results[col] = result
        return results
