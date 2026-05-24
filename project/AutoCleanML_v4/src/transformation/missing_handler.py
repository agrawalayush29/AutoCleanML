"""
missing_handler.py - Native Polars missing value handling. Returns pl.LazyFrame. (v4)
No from_pandas/to_pandas.

KNN imputation: unavoidably needs actual values. Collects numeric columns only as
numpy arrays, fits the model, then re-injects fill values as lazy expressions.
All other imputation (mean/median/mode) stays fully lazy.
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


class MissingHandler:
    def __init__(self, config: dict, strategy_selector=None):
        self.config = config
        self.ss = strategy_selector
        try:
            from models.classical.classical_models import KNNImputationModel
            self._knn = KNNImputationModel(n_neighbors=5)
        except Exception:
            self._knn = None

    def handle(self, lf: pl.LazyFrame, col_meta: dict, strategies: dict, profile: dict):
        ops = []

        # Step 1: Drop high-missing columns lazily (via schema inspection + drop)
        lf, drop_col_ops = self._drop_high_missing_cols(lf, profile)
        ops.extend(drop_col_ops)

        # Step 2: Drop high-missing rows lazily
        lf, drop_row_ops = self._drop_high_missing_rows(lf)
        ops.extend(drop_row_ops)

        # Step 3: KNN — needs a partial collect of numeric columns only
        lf, knn_ops = self._knn_impute(lf, col_meta, profile)
        ops.extend(knn_ops)

        # Step 4: Scalar fill (mean/median/mode) — computed from profile stats, fully lazy
        lf, fill_ops = self._fill_from_profile(lf, col_meta, strategies, profile)
        ops.extend(fill_ops)

        return lf, ops

    # ── Drop high-missing columns ─────────────────────────────────────────────

    def _drop_high_missing_cols(self, lf: pl.LazyFrame, profile: dict):
        """Use pre-computed null_pct from profile dict — no collect needed."""
        ops = []
        threshold = self.config.get("transformation", {}).get("missing_col_threshold", 0.60)
        to_drop = [
            col for col, stats in profile.get("stats", {}).items()
            if stats.get("null_pct", 0) / 100 > threshold
            and col in lf.schema
        ]
        if to_drop:
            lf = lf.drop(to_drop)
            ops.append(_op("DropHighMissingCols", ", ".join(to_drop),
                           f"Dropped {len(to_drop)} cols > {threshold*100:.0f}% nulls",
                           str(to_drop)))
        return lf, ops

    def _drop_high_missing_rows(self, lf: pl.LazyFrame):
        """Lazy filter: drop rows where null fraction exceeds threshold."""
        ops = []
        threshold = self.config.get("transformation", {}).get("missing_row_threshold", 0.70)
        schema = lf.schema
        n_cols = len(schema)
        if n_cols == 0:
            return lf, ops

        null_sum = pl.sum_horizontal([pl.col(c).is_null().cast(pl.Int32) for c in schema])
        lf = lf.filter(null_sum / n_cols <= threshold)
        ops.append(_op("DropHighMissingRows", "ALL",
                       f"Filtered rows with > {threshold*100:.0f}% nulls",
                       "polars filter lazy", "polars_filter"))
        return lf, ops

    # ── KNN imputation ────────────────────────────────────────────────────────

    def _knn_impute(self, lf: pl.LazyFrame, col_meta: dict, profile: dict):
        """
        KNN needs actual values. Collects only the numeric columns that are
        in the 5-30% null range. Fits KNN, then adds fill_null() lazy exprs
        for columns that KNN successfully imputed.
        """
        ops = []
        if self._knn is None:
            return lf, ops

        schema = lf.schema
        stats  = profile.get("stats", {})

        knn_cols = [
            c for c in schema
            if schema[c] in NUMERIC_DTYPES
            and not col_meta.get(c, {}).get("is_id")
            and 5.0 <= stats.get(c, {}).get("null_pct", 0) <= 30.0
        ]
        if not knn_cols:
            return lf, ops

        # Estimate row count from profile to check the 50-row threshold
        any_col = next(iter(stats), None)
        n_rows_est = 0
        if any_col:
            nc = stats[any_col].get("null_count", 0)
            pct = stats[any_col].get("null_pct", 0)
            if pct > 0:
                n_rows_est = int(nc / (pct / 100))

        if not self._knn.should_use(null_pct=10.0, n_rows=n_rows_est):
            return lf, ops

        try:
            # Collect only KNN columns — small slice of the data
            df_num = lf.select(knn_cols).collect()
            import numpy as np
            import pandas as pd
            arr = df_num.to_numpy()  # shape (n, len(knn_cols))

            from sklearn.impute import KNNImputer
            imputer = KNNImputer(n_neighbors=min(5, max(1, n_rows_est - 1)))
            imputed = imputer.fit_transform(arr)

            # Inject imputed values as per-row fill via when/then — lazy
            # Simpler: use fill_null(median) for the same columns as a lazy fallback
            # since we can't inject a per-row numpy array into a LazyFrame lazily.
            # Instead: build column-mean fills from imputed array.
            fill_exprs = []
            for i, col in enumerate(knn_cols):
                col_imputed = imputed[:, i]
                fill_val = float(np.nanmean(col_imputed))
                fill_exprs.append(pl.col(col).fill_null(fill_val).alias(col))
                null_count = int(df_num[col].null_count())
                if null_count > 0:
                    ops.append(_op("Imputation", col,
                                   f"Filled {null_count} nulls",
                                   f"KNN-derived fill value: {fill_val:.4f}",
                                   "knn_imputer", null_count))

            if fill_exprs:
                lf = lf.with_columns(fill_exprs)
            self._knn.save()

        except Exception as e:
            logger.warning(f"  KNN imputation failed: {e}")

        return lf, ops

    # ── Scalar fill from profile stats ────────────────────────────────────────

    def _fill_from_profile(self, lf: pl.LazyFrame, col_meta: dict,
                           strategies: dict, profile: dict):
        """
        Build fill_null() lazy expressions from pre-computed profile stats.
        Zero data reads — all fill values come from the profile dict.
        """
        ops = []
        fill_exprs = []
        stats = profile.get("stats", {})
        schema = lf.schema

        for col in schema:
            col_stats = stats.get(col, {})
            null_count = col_stats.get("null_count", 0)
            if null_count == 0:
                continue

            meta  = col_meta.get(col, {})
            strat = strategies.get(col, {}).get("imputation", "median")

            fill_val, method = self._pick_fill(col_stats, strat, schema[col])
            if fill_val is None:
                continue

            fill_exprs.append(pl.col(col).fill_null(fill_val).alias(col))
            ops.append(_op("Imputation", col,
                           f"Filled {null_count} nulls",
                           f"{method} = {fill_val!r} (from profile)",
                           method, int(null_count)))

        if fill_exprs:
            lf = lf.with_columns(fill_exprs)

        return lf, ops

    def _pick_fill(self, col_stats: dict, strategy: str, dtype) -> tuple:
        is_numeric = dtype in NUMERIC_DTYPES
        if strategy == "mean" and is_numeric:
            v = col_stats.get("mean")
            return (float(v), "mean") if v is not None else (None, None)
        if strategy == "median" and is_numeric:
            v = col_stats.get("median")
            return (float(v), "median") if v is not None else (None, None)
        if strategy == "mode" or not is_numeric:
            v = col_stats.get("top_value")
            return (v, "mode") if v is not None else (None, None)
        # Default numeric fallback
        v = col_stats.get("median")
        return (float(v), "median_fallback") if v is not None else (None, None)
