"""
relationship_detector.py - Detects inter-column relationships (v3.2)

Polars benefits:
  - pearson_corr() in Rust for pairwise correlations
  - Faster than pandas .corr() for wide DataFrames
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


class RelationshipDetector:
    def __init__(self, config: dict):
        self.config = config
        self.use_polars = POLARS_AVAILABLE and config.get("performance", {}).get("use_polars", True)

    def detect(self, df: pd.DataFrame, col_meta: dict) -> list:
        relationships = []
        numeric_cols = df.select_dtypes(include=np.number).columns.tolist()

        if len(numeric_cols) >= 2:
            if self.use_polars:
                near_dupe_pairs = self._find_near_duplicates_polars(df, numeric_cols)
            else:
                near_dupe_pairs = self._find_near_duplicates_pandas(df, numeric_cols)

            for pair in near_dupe_pairs:
                relationships.append({
                    "type": "near_duplicate_columns",
                    "col_a": pair["col_a"],
                    "col_b": pair["col_b"],
                    "correlation": pair["correlation"],
                })

        # Geographic triplets: city/state/zip consistency
        geo_sets = self._find_geo_triplets(df.columns.tolist())
        for triplet in geo_sets:
            relationships.append({"type": "geographic_group", "columns": triplet})

        return relationships

    def _find_near_duplicates_polars(self, df: pd.DataFrame, numeric_cols: list) -> list:
        """
        Use Polars pearson_corr() for fast pairwise correlation checks.
        Polars computes this in Rust with no GIL overhead.
        """
        try:
            df_pl = pl.from_pandas(df[numeric_cols].dropna())
            pairs = []
            for i, col_a in enumerate(numeric_cols):
                for col_b in numeric_cols[i + 1:]:
                    if col_a not in df_pl.columns or col_b not in df_pl.columns:
                        continue
                    corr_val = df_pl.select(
                        pl.corr(col_a, col_b).alias("c")
                    ).item()
                    if corr_val is not None and abs(corr_val) >= 0.99:
                        pairs.append({
                            "col_a": col_a,
                            "col_b": col_b,
                            "correlation": round(float(corr_val), 6),
                        })
            return pairs
        except Exception as e:
            logger.debug(f"  Polars relationship detection failed ({e}), using pandas")
            return self._find_near_duplicates_pandas(df, numeric_cols)

    def _find_near_duplicates_pandas(self, df: pd.DataFrame, numeric_cols: list) -> list:
        corr = df[numeric_cols].corr().abs()
        pairs = []
        for i in range(len(numeric_cols)):
            for j in range(i + 1, len(numeric_cols)):
                val = corr.iloc[i, j]
                if val >= 0.99:
                    pairs.append({
                        "col_a": numeric_cols[i],
                        "col_b": numeric_cols[j],
                        "correlation": float(val),
                    })
        return pairs

    def _find_geo_triplets(self, columns: list) -> list:
        cols_lower = {c.lower(): c for c in columns}
        triplets = []
        geo_keywords = [["city", "state", "zip"], ["lat", "lon"], ["address", "city", "country"]]
        for group in geo_keywords:
            found = [cols_lower[k] for k in group if k in cols_lower]
            if len(found) >= 2:
                triplets.append(found)
        return triplets
