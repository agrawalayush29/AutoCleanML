"""
duplicate_resolver.py  —  AutoCleanML v4  (strict lazy / zero full-collect)

Large files: column dedup uses df_sample; row dedup is skipped entirely
(unique() on 200 M rows would buffer everything in RAM).
Small files: collect is safe.
"""
from __future__ import annotations

import polars as pl
from src.core.logger import logger

NUMERIC_DTYPES = (
    pl.Int8, pl.Int16, pl.Int32, pl.Int64,
    pl.UInt8, pl.UInt16, pl.UInt32, pl.UInt64,
    pl.Float32, pl.Float64,
)


def _op(operation, column, action, details, method=None, rows=0):
    return dict(
        operation=operation, column=column, action=action,
        details=details, method=method, rows_affected=rows,
    )


class DuplicateResolver:
    def __init__(self, config: dict):
        self.config = config

    def resolve(
        self,
        lf: pl.LazyFrame,
        col_meta: dict,
        df_sample: "pl.DataFrame | None" = None,
    ):
        ops = []

        logger.info("  [DupResolver] Checking duplicate columns...")
        lf, col_ops = self._resolve_duplicate_columns(lf, col_meta, df_sample)
        ops.extend(col_ops)

        if df_sample is not None:
            # Large file: .unique() on 200 M rows buffers all rows — skip
            logger.info(
                "  [DupResolver] Row dedup skipped for large file "
                "(unique() on 200M rows needs full RAM)"
            )
        else:
            logger.info("  [DupResolver] Checking duplicate rows...")
            lf, row_ops = self._resolve_duplicate_rows(lf)
            ops.extend(row_ops)

        logger.info("  [DupResolver] Done")
        return lf, ops

    def _resolve_duplicate_columns(
        self,
        lf: pl.LazyFrame,
        col_meta: dict,
        df_sample: "pl.DataFrame | None",
    ):
        ops = []
        threshold = self.config.get("transformation", {}).get(
            "duplicate_col_corr_threshold", 0.999
        )
        schema       = lf.collect_schema()
        numeric_cols = [
            c for c in schema
            if schema[c] in NUMERIC_DTYPES
            and not col_meta.get(c, {}).get("is_id")
        ]
        to_drop: set[str] = set()

        if len(numeric_cols) > 1:
            try:
                if df_sample is not None:
                    # Large file: use sample — never collect lf
                    available = [c for c in numeric_cols if c in df_sample.columns]
                    df_num = df_sample.select(available).drop_nulls()
                    logger.info(
                        f"  [DupResolver] Column corr on sample ({len(df_num):,} rows)"
                    )
                else:
                    # Small file: safe to collect a subset
                    df_num = lf.select(numeric_cols).drop_nulls().collect()

                checked: set[tuple] = set()
                for i, col_a in enumerate(df_num.columns):
                    if col_a in to_drop:
                        continue
                    for col_b in df_num.columns[i + 1:]:
                        if col_b in to_drop or (col_a, col_b) in checked:
                            continue
                        checked.add((col_a, col_b))
                        corr = df_num.select(pl.pearson_corr(col_a, col_b)).item()
                        if corr is not None and abs(corr) >= threshold:
                            to_drop.add(col_b)
                            ops.append(_op(
                                "DropDuplicateColumn", col_b,
                                f"Near-duplicate of '{col_a}'",
                                f"pearson_corr={corr:.6f} >= {threshold}",
                                "polars_pearson_corr",
                            ))
            except Exception as exc:
                logger.debug(f"  Column dedup failed: {exc}")

        if to_drop:
            lf = lf.drop(list(to_drop))
        return lf, ops

    def _resolve_duplicate_rows(self, lf: pl.LazyFrame):
        """Small files only — .unique() is lazy but collects at execution."""
        ops = []
        lf = lf.unique(maintain_order=False)
        ops.append(_op(
            "Deduplication", "ALL",
            "Duplicate rows removed (lazy)",
            "polars .unique(maintain_order=False)",
            "polars_unique",
        ))
        return lf, ops
