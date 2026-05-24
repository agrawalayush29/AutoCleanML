"""
statistical_profiler.py - Native Polars profiling. Accepts pl.LazyFrame or pl.DataFrame. (v4)
No from_pandas/to_pandas. Receives a LazyFrame, collects it once for stats, returns dict.
"""
import polars as pl
from src.core.logger import logger

NUMERIC_DTYPES = (
    pl.Int8, pl.Int16, pl.Int32, pl.Int64,
    pl.UInt8, pl.UInt16, pl.UInt32, pl.UInt64,
    pl.Float32, pl.Float64,
)


class StatisticalProfiler:
    def __init__(self, config: dict):
        self.config = config

    def profile(self, lf: "pl.LazyFrame | pl.DataFrame") -> dict:
        """
        Accepts pl.LazyFrame (from DataLoader) or pl.DataFrame (profile sample).
        Collects once, runs all stats natively in Polars, returns dict.
        """
        try:
            df = lf.collect() if isinstance(lf, pl.LazyFrame) else lf
            return self._profile_polars(df)
        except Exception as e:
            logger.warning(f"  StatisticalProfiler failed: {e}")
            return {}

    def _profile_polars(self, df: pl.DataFrame) -> dict:
        n = len(df)
        stats = {}

        for col in df.columns:
            series = df[col]
            null_count   = series.null_count()
            unique_count = series.n_unique()

            col_stat = {
                "null_count":   int(null_count),
                "null_pct":     round(null_count / max(n, 1) * 100, 2),
                "unique_count": int(unique_count),
                "cardinality":  unique_count / max(n, 1),
                "dtype":        str(series.dtype),
            }

            non_null = series.drop_nulls()

            if series.dtype in NUMERIC_DTYPES and len(non_null) > 0:
                q1   = float(non_null.quantile(0.25, interpolation="nearest"))
                q3   = float(non_null.quantile(0.75, interpolation="nearest"))
                iqr  = q3 - q1
                col_stat.update({
                    "mean":          float(non_null.mean()),
                    "std":           float(non_null.std()) if len(non_null) > 1 else 0.0,
                    "min":           float(non_null.min()),
                    "max":           float(non_null.max()),
                    "median":        float(non_null.median()),
                    "q1":            q1,
                    "q3":            q3,
                    "skew":          float(non_null.skew()) if len(non_null) > 2 else 0.0,
                    "kurt":          float(non_null.kurtosis()) if len(non_null) > 3 else 0.0,
                    "zeros":         int((non_null == 0).sum()),
                    "negative":      int((non_null < 0).sum()),
                    "outlier_count": int(
                        ((non_null < q1 - 1.5 * iqr) | (non_null > q3 + 1.5 * iqr)).sum()
                    ),
                })
            elif len(non_null) > 0:
                vc = non_null.value_counts(sort=True)
                top_val  = vc[vc.columns[0]][0] if len(vc) > 0 else None
                top_freq = int(vc[vc.columns[1]][0]) if len(vc) > 0 else 0
                col_stat["top_value"]    = str(top_val) if top_val is not None else None
                col_stat["top_freq"]     = top_freq
                col_stat["top_freq_pct"] = round(top_freq / max(len(non_null), 1) * 100, 2)

            stats[col] = col_stat

        return stats
