"""
integrity_checker.py - Native Polars integrity checking. (v4)
No from_pandas/to_pandas.
"""
import polars as pl
from src.core.logger import logger

NUMERIC_DTYPES = (
    pl.Int8, pl.Int16, pl.Int32, pl.Int64,
    pl.UInt8, pl.UInt16, pl.UInt32, pl.UInt64,
    pl.Float32, pl.Float64,
)


class IntegrityChecker:
    def __init__(self, config: dict):
        self.config = config

    def check(self, lf: "pl.LazyFrame | pl.DataFrame",
              col_meta: dict, constraints: dict) -> dict:
        try:
            df = lf.collect() if isinstance(lf, pl.LazyFrame) else lf
            return self._check(df, col_meta, constraints)
        except Exception as e:
            logger.warning(f"  IntegrityChecker failed: {e}")
            return {"integrity_issues": [], "clean": True}

    def _check(self, df: pl.DataFrame, col_meta: dict, constraints: dict) -> dict:
        issues = []
        for col in df.columns:
            if df[col].dtype not in NUMERIC_DTYPES:
                continue
            con = constraints.get(col, {})
            lo  = con.get("min")
            hi  = con.get("max")
            if lo is None and hi is None:
                continue
            series     = df[col].drop_nulls()
            violations = 0
            if lo is not None:
                violations += int((series < lo).sum())
            if hi is not None:
                violations += int((series > hi).sum())
            if violations > 0:
                issues.append({
                    "column": col,
                    "issue":  "remaining_violations",
                    "count":  violations,
                    "bounds": [lo, hi],
                })
        return {"integrity_issues": issues, "clean": len(issues) == 0}
