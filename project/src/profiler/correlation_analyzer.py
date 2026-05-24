"""
correlation_analyzer.py - Native Polars correlation. (v4)
No from_pandas/to_pandas. Pure pl.DataFrame throughout.
"""
import polars as pl
from src.core.logger import logger

NUMERIC_DTYPES = (
    pl.Int8, pl.Int16, pl.Int32, pl.Int64,
    pl.UInt8, pl.UInt16, pl.UInt32, pl.UInt64,
    pl.Float32, pl.Float64,
)


class CorrelationAnalyzer:
    def __init__(self, config: dict):
        self.config = config
        self.threshold = config.get("profiler", {}).get("correlation_threshold", 0.95)

    def analyze(self, lf: "pl.LazyFrame | pl.DataFrame") -> dict:
        try:
            df = lf.collect() if isinstance(lf, pl.LazyFrame) else lf
            return self._analyze(df)
        except Exception as e:
            logger.warning(f"  CorrelationAnalyzer failed: {e}")
            return {"matrix": {}, "high_correlation_pairs": []}

    def _analyze(self, df: pl.DataFrame) -> dict:
        numeric_cols = [c for c in df.columns if df[c].dtype in NUMERIC_DTYPES]
        if len(numeric_cols) < 2:
            return {"matrix": {}, "high_correlation_pairs": []}

        # Drop nulls only across numeric subset
        df_num = df.select(numeric_cols).drop_nulls()
        cols = df_num.columns
        high_pairs = []
        matrix = {c: {} for c in cols}

        for i, col_a in enumerate(cols):
            matrix[col_a][col_a] = 1.0
            for col_b in cols[i + 1:]:
                val = df_num.select(pl.corr(col_a, col_b)).item()
                val = float(val) if val is not None else 0.0
                matrix[col_a][col_b] = val
                matrix[col_b][col_a] = val
                if abs(val) >= self.threshold:
                    high_pairs.append({
                        "col_a": col_a,
                        "col_b": col_b,
                        "correlation": round(val, 6),
                    })

        logger.info(f"  Correlation: {len(high_pairs)} high-corr pairs")
        return {"matrix": matrix, "high_correlation_pairs": high_pairs}
