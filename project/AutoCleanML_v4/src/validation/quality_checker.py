"""
quality_checker.py - Native Polars quality scoring. (v4)
No from_pandas/to_pandas. Accepts pl.LazyFrame or pl.DataFrame.
"""
import numpy as np
import polars as pl
from src.core.logger import logger

NUMERIC_DTYPES = (
    pl.Int8, pl.Int16, pl.Int32, pl.Int64,
    pl.UInt8, pl.UInt16, pl.UInt32, pl.UInt64,
    pl.Float32, pl.Float64,
)


class QualityChecker:
    def __init__(self, config: dict):
        self.config = config

    def check(self, lf_before: "pl.LazyFrame | pl.DataFrame",
              lf_after:  "pl.LazyFrame | pl.DataFrame",
              operation_log: list) -> dict:
        try:
            df_before = lf_before.collect() if isinstance(lf_before, pl.LazyFrame) else lf_before
            df_after  = lf_after.collect()  if isinstance(lf_after,  pl.LazyFrame) else lf_after
            return self._check(df_before, df_after, operation_log)
        except Exception as e:
            logger.warning(f"  QualityChecker failed: {e}")
            return {"overall_score": 0, "dimensions": {}, "summary": {}}

    def _check(self, df_before: pl.DataFrame, df_after: pl.DataFrame,
               operation_log: list) -> dict:
        n_rows  = len(df_after)
        n_cols  = len(df_after.columns)
        n_cells = max(n_rows * n_cols, 1)

        # 1. Completeness
        total_nulls  = sum(df_after.null_count().row(0))
        completeness = round((1 - total_nulls / n_cells) * 100, 1)

        # 2. Uniqueness
        n_dupes   = int(df_after.is_duplicated().sum())
        uniqueness = round((1 - n_dupes / max(n_rows, 1)) * 100, 1)

        # 3. Validity
        violated_cols = len({
            o.get("column", "") for o in operation_log
            if o["operation"] == "DomainViolation"
        })
        validity = round(max(0, (1 - violated_cols / max(len(df_before.columns), 1)) * 100), 1)

        # 4. Consistency — mixed type strings
        mixed = 0
        for col in df_after.columns:
            if df_after[col].dtype == pl.Utf8:
                sample = df_after[col].drop_nulls().head(200)
                types  = set()
                for v in sample:
                    try:    float(v); types.add("num")
                    except: types.add("str")
                if len(types) > 1:
                    mixed += 1
        consistency = round(max(0, 100 - (mixed / max(n_cols, 1)) * 100), 1)

        # 5. Accuracy
        n_fixed = sum(
            o.get("rows_affected", 0) for o in operation_log
            if o["operation"] in ("OutlierCapping", "DomainViolation",
                                  "Imputation", "IsolationForestOutlier")
        )
        fix_rate = n_fixed / max(len(df_before) * len(df_before.columns), 1)
        accuracy = round(max(0, 100 - fix_rate * 100), 1)

        dims    = dict(Completeness=completeness, Uniqueness=uniqueness,
                       Validity=validity, Consistency=consistency, Accuracy=accuracy)
        overall = round(float(np.mean(list(dims.values()))), 1)

        return {
            "overall_score": overall,
            "dimensions":    dims,
            "summary": {
                "original_shape":   list(df_before.shape),
                "cleaned_shape":    list(df_after.shape),
                "rows_removed":     int(len(df_before) - len(df_after)),
                "cols_changed":     int(len(df_before.columns) - len(df_after.columns)),
                "total_operations": len(operation_log),
            }
        }
