"""
feature_engineer.py - Native Polars feature engineering. Returns pl.LazyFrame. (v4)
No from_pandas/to_pandas. Date extraction and row aggregates are lazy expressions.
"""
import polars as pl
from src.core.logger import logger

NUMERIC_DTYPES = (
    pl.Int8, pl.Int16, pl.Int32, pl.Int64,
    pl.UInt8, pl.UInt16, pl.UInt32, pl.UInt64,
    pl.Float32, pl.Float64,
)


def _op(operation, column, action, details, method=None, rows=0):
    return dict(operation=operation, column=column, action=action,
                details=details, method=method, rows_affected=rows)


class FeatureEngineer:
    def __init__(self, config: dict):
        self.config = config

    def engineer(self, lf: pl.LazyFrame, col_meta: dict, target_col: str):
        ops = []
        if self.config.get("feature_engineering", {}).get("create_date_features", True):
            lf, date_ops = self._extract_dates(lf, col_meta)
            ops.extend(date_ops)
        if self.config.get("feature_engineering", {}).get("create_aggregate_features", True):
            lf, agg_ops = self._aggregates(lf, col_meta, target_col)
            ops.extend(agg_ops)
        return lf, ops

    def _extract_dates(self, lf: pl.LazyFrame, col_meta: dict):
        """Build date-component expressions lazily. No data read."""
        ops = []
        schema = lf.schema
        date_cols = [
            c for c in schema
            if col_meta.get(c, {}).get("is_datetime")
            and schema[c] in (pl.Date, pl.Datetime, pl.Utf8)
        ]
        if not date_cols:
            return lf, ops

        new_exprs  = []
        cols_to_drop = []

        for col in date_cols:
            if col not in schema:
                continue
            dtype = schema[col]

            # If still Utf8, try casting to Datetime lazily
            if dtype == pl.Utf8:
                lf = lf.with_columns(
                    pl.col(col).str.to_datetime(format=None, strict=False).alias(col)
                )
                schema = lf.schema  # refresh schema after cast
                if schema.get(col) not in (pl.Date, pl.Datetime):
                    continue  # cast failed, skip

            new_exprs.extend([
                pl.col(col).dt.year().alias(f"{col}_year"),
                pl.col(col).dt.month().alias(f"{col}_month"),
                pl.col(col).dt.day().alias(f"{col}_day"),
                pl.col(col).dt.weekday().alias(f"{col}_dayofweek"),
                pl.col(col).dt.quarter().alias(f"{col}_quarter"),
                (pl.col(col).dt.weekday() >= 5).cast(pl.Int8).alias(f"{col}_is_weekend"),
            ])
            cols_to_drop.append(col)
            ops.append(_op(
                "DateFeatureExtraction", col,
                "Created 6 date features, dropped original",
                f"year/month/day/dayofweek/quarter/is_weekend (lazy)",
                "polars_dt_lazy"
            ))

        if new_exprs:
            lf = lf.with_columns(new_exprs).drop(cols_to_drop)

        return lf, ops

    def _aggregates(self, lf: pl.LazyFrame, col_meta: dict, target_col: str):
        """Row-wise mean and std across numeric cols — lazy horizontal ops."""
        ops = []
        schema = lf.schema
        num_cols = [
            c for c in schema
            if schema[c] in NUMERIC_DTYPES
            and c != target_col
            and not col_meta.get(c, {}).get("is_id")
        ]
        if len(num_cols) < 3:
            return lf, ops

        lf = lf.with_columns([
            pl.mean_horizontal([pl.col(c) for c in num_cols]).alias("_numeric_row_mean"),
            pl.std_horizontal([pl.col(c)  for c in num_cols]).alias("_numeric_row_std"),
        ])
        ops.append(_op(
            "AggregateFeatures", "ALL_NUMERIC",
            "Created _numeric_row_mean and _numeric_row_std",
            f"Aggregated across {len(num_cols)} cols (polars horizontal lazy)",
            "polars_horizontal_lazy"
        ))
        return lf, ops
