"""
duplicate_resolver.py - Native Polars duplicate resolution. Returns pl.LazyFrame. (v4)
No from_pandas/to_pandas.

Note: duplicate COLUMN detection (correlation-based) needs .collect() on the numeric
subset only — this is unavoidable since we need actual values to compute correlation.
Row deduplication stays fully lazy via .unique().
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


class DuplicateResolver:
    def __init__(self, config: dict):
        self.config = config

    def resolve(self, lf: pl.LazyFrame, col_meta: dict):
        ops = []
        lf, col_ops = self._resolve_duplicate_columns(lf, col_meta)
        ops.extend(col_ops)
        lf, row_ops = self._resolve_duplicate_rows(lf)
        ops.extend(row_ops)
        return lf, ops

    def _resolve_duplicate_columns(self, lf: pl.LazyFrame, col_meta: dict):
        """
        Correlation-based duplicate column detection.
        Collects only the numeric subset (small) to compute pairwise correlations.
        The main LazyFrame is never collected.
        """
        ops = []
        corr_threshold = self.config.get("transformation", {}).get(
            "duplicate_col_corr_threshold", 0.999
        )
        schema = lf.schema
        numeric_cols = [
            c for c in schema
            if schema[c] in NUMERIC_DTYPES
            and not col_meta.get(c, {}).get("is_id")
        ]
        to_drop = set()

        if len(numeric_cols) > 1:
            try:
                # Collect only the numeric columns, drop nulls — typically small
                df_num = lf.select(numeric_cols).drop_nulls().collect()
                checked = set()
                for i, col_a in enumerate(numeric_cols):
                    if col_a in to_drop:
                        continue
                    for col_b in numeric_cols[i + 1:]:
                        if col_b in to_drop or (col_a, col_b) in checked:
                            continue
                        checked.add((col_a, col_b))
                        corr = df_num.select(pl.pearson_corr(col_a, col_b)).item()
                        if corr is not None and abs(corr) >= corr_threshold:
                            to_drop.add(col_b)
                            ops.append(_op(
                                "DropDuplicateColumn", col_b,
                                f"Near-duplicate of '{col_a}'",
                                f"pearson_corr={corr:.6f} >= {corr_threshold}",
                                "polars_pearson_corr"
                            ))
            except Exception as e:
                logger.debug(f"  Column dedup failed: {e}")

        if to_drop:
            lf = lf.drop(list(to_drop))

        return lf, ops

    def _resolve_duplicate_rows(self, lf: pl.LazyFrame):
        """
        Lazy unique() — Polars deduplicates during the collect() pass.
        No data read here.
        """
        ops = []
        # .unique() is a lazy operation — adds it to the query plan
        lf_deduped = lf.unique(maintain_order=True)
        # We can't know n_removed without collecting, so log it as "dedup applied"
        ops.append(_op(
            "Deduplication", "ALL",
            "Duplicate rows removed",
            "polars .unique(maintain_order=True) lazy",
            "polars_unique"
        ))
        return lf_deduped, ops
