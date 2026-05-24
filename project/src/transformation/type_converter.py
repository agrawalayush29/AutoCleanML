"""
type_converter.py - Native Polars type conversion. Returns pl.LazyFrame. (v4)
No from_pandas/to_pandas. Builds lazy expressions, adds them to the LazyFrame.
"""
import polars as pl
from src.core.logger import logger

BOOL_TRUE  = {"true", "yes", "1", "y", "on", "t"}
BOOL_FALSE = {"false", "no", "0", "n", "off", "f"}


def _op(operation, column, action, details, method=None, rows=0):
    return dict(operation=operation, column=column, action=action,
                details=details, method=method, rows_affected=rows)


class TypeConverter:
    def __init__(self, config: dict):
        self.config = config

    def convert(self, lf: pl.LazyFrame, col_meta: dict):
        """
        Returns (pl.LazyFrame, ops). All casts added as lazy expressions —
        no data is read or copied. Actual work deferred until collect().
        """
        ops = []
        cast_exprs = []
        bool_cols  = []

        # We need schema info without collecting. Fetch from the lazy schema.
        schema = lf.collect_schema()

        for col, meta in col_meta.items():
            if col not in schema:
                continue
            dtype = schema[col]
            sem   = meta.get("semantic_type", "")

            if meta.get("is_boolean") or sem == "boolean":
                if dtype == pl.Utf8:
                    bool_cols.append(col)

            elif meta.get("is_datetime") or sem in ("date", "date_iso", "timestamp"):
                if dtype == pl.Utf8:
                    cast_exprs.append(
                        pl.col(col).str.to_datetime(format=None, strict=False).alias(col)
                    )
                    ops.append(_op("TypeConversion", col, "String → Datetime",
                                   "polars str.to_datetime lazy", "polars_cast"))

            elif meta.get("is_numeric") and dtype == pl.Utf8:
                cast_exprs.append(
                    pl.col(col).str.strip_chars()
                               .cast(pl.Float64, strict=False)
                               .alias(col)
                )
                ops.append(_op("TypeConversion", col, "String → Float64",
                               "polars cast strict=False lazy", "polars_cast"))

            elif dtype == pl.Utf8:
                # Whitespace strip — lazy expression, no data read
                cast_exprs.append(pl.col(col).str.strip_chars().alias(col))
                ops.append(_op("Whitespace", col, "Strip whitespace",
                               "str.strip_chars() lazy", "polars_strip"))

        if cast_exprs:
            lf = lf.with_columns(cast_exprs)

        # Boolean normalization using when/then — compatible with all Polars versions
        for col in bool_cols:
            true_vals  = list(BOOL_TRUE)
            false_vals = list(BOOL_FALSE)
            lf = lf.with_columns(
                pl.when(pl.col(col).str.to_lowercase().is_in(true_vals))
                .then(pl.lit(True))
                .when(pl.col(col).str.to_lowercase().is_in(false_vals))
                .then(pl.lit(False))
                .otherwise(None)
                .cast(pl.Boolean)
                .alias(col)
            )
            ops.append(_op("TypeConversion", col, "Mixed bool → Boolean",
                           "polars when/then is_in lazy", "polars_bool_norm"))

        return lf, ops
