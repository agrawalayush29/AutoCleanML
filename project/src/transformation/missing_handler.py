"""
missing_handler.py  —  AutoCleanML v4  (strict lazy / zero full-collect)

Large files (df_sample provided):
  - Column null-drop uses profile stats (no collect)
  - Row null-filter skipped (fold over 200 M rows is too slow)
  - KNN fits on df_sample only
  - Fill-from-profile uses pre-computed stats (no collect)

Small files (df_sample = None):
  - All paths safe to collect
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


class MissingHandler:
    def __init__(self, config: dict, strategy_selector=None):
        self.config = config
        self.ss     = strategy_selector
        try:
            from models.classical.classical_models import KNNImputationModel
            self._knn = KNNImputationModel(n_neighbors=5)
        except Exception:
            self._knn = None

    def handle(
        self,
        lf: pl.LazyFrame,
        col_meta: dict,
        strategies: dict,
        profile: dict,
        df_sample: "pl.DataFrame | None" = None,
    ):
        ops = []

        logger.info("  [Missing] Dropping high-missing columns...")
        lf, ops1 = self._drop_high_missing_cols(lf, profile)
        ops.extend(ops1)

        if df_sample is not None:
            logger.info(
                "  [Missing] Row null-filter skipped for large file "
                "(fold over 200M rows is too expensive)"
            )
        else:
            logger.info("  [Missing] Filtering high-missing rows...")
            lf, ops2 = self._drop_high_missing_rows(lf)
            ops.extend(ops2)

        logger.info("  [Missing] Running KNN imputation...")
        lf, ops3 = self._knn_impute(lf, col_meta, profile, df_sample)
        ops.extend(ops3)

        logger.info("  [Missing] Filling remaining nulls from profile stats...")
        lf, ops4 = self._fill_from_profile(lf, col_meta, strategies, profile)
        ops.extend(ops4)

        logger.info("  [Missing] Done")
        return lf, ops

    # ------------------------------------------------------------------ #

    def _drop_high_missing_cols(self, lf: pl.LazyFrame, profile: dict):
        ops      = []
        threshold = self.config.get("transformation", {}).get("missing_col_threshold", 0.60)
        schema   = lf.collect_schema()
        to_drop  = [
            col for col, cs in profile.get("stats", {}).items()
            if cs.get("null_pct", 0) / 100 > threshold and col in schema
        ]
        if to_drop:
            lf = lf.drop(to_drop)
            ops.append(_op(
                "DropHighMissingCols", ", ".join(to_drop),
                f"Dropped {len(to_drop)} cols > {threshold*100:.0f}% nulls",
                str(to_drop),
            ))
        return lf, ops

    def _drop_high_missing_rows(self, lf: pl.LazyFrame):
        """Small files only."""
        ops       = []
        threshold = self.config.get("transformation", {}).get("missing_row_threshold", 0.70)
        schema    = lf.collect_schema()
        n_cols    = len(schema)
        if n_cols == 0:
            return lf, ops
        null_exprs = [pl.col(c).is_null().cast(pl.Int32) for c in schema]
        null_sum   = pl.fold(
            acc=pl.lit(0, dtype=pl.Int32),
            function=lambda acc, x: acc + x,
            exprs=null_exprs,
        )
        lf = lf.filter(null_sum / n_cols <= threshold)
        ops.append(_op(
            "DropHighMissingRows", "ALL",
            f"Filtered rows > {threshold*100:.0f}% nulls (lazy filter)",
            "polars fold+filter lazy", "polars_filter",
        ))
        return lf, ops

    def _knn_impute(
        self,
        lf: pl.LazyFrame,
        col_meta: dict,
        profile: dict,
        df_sample: "pl.DataFrame | None",
    ):
        ops = []
        if self._knn is None:
            return lf, ops

        schema = lf.collect_schema()
        stats  = profile.get("stats", {})

        knn_cols = [
            c for c in schema
            if schema[c] in NUMERIC_DTYPES
            and not col_meta.get(c, {}).get("is_id")
            and 5.0 <= stats.get(c, {}).get("null_pct", 0) <= 30.0
        ]
        if not knn_cols:
            logger.info("  [Missing] No columns in KNN range (5-30% null) — skipping")
            return lf, ops

        n_rows_est = self._estimate_rows(stats)
        if not self._knn.should_use(null_pct=10.0, n_rows=n_rows_est):
            return lf, ops

        try:
            if df_sample is not None:
                available = [c for c in knn_cols if c in df_sample.columns]
                if not available:
                    return lf, ops
                df_num = df_sample.select(available)
                logger.info(
                    f"  [KNN] Fitting on sample ({len(df_num):,} rows), "
                    f"cols: {available}"
                )
            else:
                # Small file — safe to collect a subset
                df_num = lf.select(knn_cols).collect()

            import numpy as np
            from sklearn.impute import KNNImputer

            arr     = df_num.to_numpy()
            imputer = KNNImputer(n_neighbors=min(5, max(1, len(arr) - 1)))
            imputed = imputer.fit_transform(arr)

            fill_exprs = []
            for i, col in enumerate(df_num.columns):
                fill_val   = float(np.nanmean(imputed[:, i]))
                fill_exprs.append(pl.col(col).fill_null(fill_val).alias(col))
                null_count = int(df_num[col].null_count())
                if null_count > 0:
                    ops.append(_op(
                        "Imputation", col,
                        f"Filled {null_count} nulls",
                        f"KNN fill value: {fill_val:.4f}",
                        "knn_imputer", null_count,
                    ))
            if fill_exprs:
                lf = lf.with_columns(fill_exprs)
        except Exception as exc:
            logger.warning(f"  KNN imputation failed: {exc}")
        return lf, ops

    def _fill_from_profile(
        self,
        lf: pl.LazyFrame,
        col_meta: dict,
        strategies: dict,
        profile: dict,
    ):
        ops        = []
        fill_exprs = []
        stats      = profile.get("stats", {})
        schema     = lf.collect_schema()

        for col in schema:
            cs         = stats.get(col, {})
            null_count = cs.get("null_count", 0)
            if null_count == 0:
                continue
            strat              = strategies.get(col, {}).get("imputation", "median")
            fill_val, method   = self._pick_fill(cs, strat, schema[col])
            if fill_val is None:
                continue
            fill_exprs.append(pl.col(col).fill_null(fill_val).alias(col))
            ops.append(_op(
                "Imputation", col,
                f"Filled {null_count} nulls",
                f"{method} = {fill_val!r} (from profile)",
                method, int(null_count),
            ))

        if fill_exprs:
            lf = lf.with_columns(fill_exprs)
        return lf, ops

    def _pick_fill(self, col_stats: dict, strategy: str, dtype) -> tuple:
        is_num = dtype in NUMERIC_DTYPES
        if strategy == "mean" and is_num:
            v = col_stats.get("mean")
            return (float(v), "mean") if v is not None else (None, None)
        if strategy == "median" and is_num:
            v = col_stats.get("median")
            return (float(v), "median") if v is not None else (None, None)
        if strategy == "mode" or not is_num:
            v = col_stats.get("top_value")
            return (v, "mode") if v is not None else (None, None)
        v = col_stats.get("median")
        return (float(v), "median_fallback") if v is not None else (None, None)

    def _estimate_rows(self, stats: dict) -> int:
        for cs in stats.values():
            pct = cs.get("null_pct", 0)
            nc  = cs.get("null_count", 0)
            if pct > 0:
                return int(nc / (pct / 100))
        return 0
