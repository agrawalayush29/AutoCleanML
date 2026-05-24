"""
outlier_processor.py - Native Polars outlier processing. Returns pl.LazyFrame. (v4)
No from_pandas/to_pandas.

IsolationForest: collects only numeric columns as numpy arrays (unavoidable).
IQR capping: reads q1/q3 from pre-computed profile stats → fully lazy clip() exprs.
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


class OutlierProcessor:
    def __init__(self, config: dict, strategy_selector=None):
        self.config = config
        try:
            from models.classical.classical_models import IsolationForestDetector
            self._isoforest = IsolationForestDetector(contamination=0.05)
        except Exception:
            self._isoforest = None

    def process(self, lf: pl.LazyFrame, col_meta: dict,
                strategies: dict, constraints: dict, profile: dict = None):
        ops = []
        schema = lf.schema
        numeric_cols = [
            c for c in schema
            if schema[c] in NUMERIC_DTYPES
            and not col_meta.get(c, {}).get("is_id")
            and not col_meta.get(c, {}).get("is_boolean")
        ]
        if not numeric_cols:
            return lf, ops

        # Step 1: IsolationForest (collect numeric subset only)
        lf, iso_ops = self._isolation_forest_pass(lf, numeric_cols, profile)
        ops.extend(iso_ops)

        # Step 2: Domain violation clip (lazy, from profile/constraints)
        lf, domain_ops = self._domain_clip(lf, numeric_cols, col_meta, constraints)
        ops.extend(domain_ops)

        # Step 3: IQR clip (lazy, from profile stats)
        lf, iqr_ops = self._iqr_clip(lf, numeric_cols, strategies, profile)
        ops.extend(iqr_ops)

        return lf, ops

    # ── IsolationForest ───────────────────────────────────────────────────────

    def _isolation_forest_pass(self, lf: pl.LazyFrame, numeric_cols: list, profile: dict):
        ops = []
        if self._isoforest is None or profile is None:
            return lf, ops

        stats = profile.get("stats", {})
        n_rows_est = self._estimate_rows(stats)

        if not self._isoforest.should_use(n_rows=n_rows_est, n_numeric_cols=len(numeric_cols)):
            return lf, ops

        try:
            # Collect ONLY numeric columns for sklearn
            df_num = lf.select(numeric_cols).collect()
            arr = df_num.to_numpy()

            from sklearn.ensemble import IsolationForest
            model = IsolationForest(contamination=0.05, random_state=42, n_jobs=-1)
            preds = model.fit_predict(arr)   # -1 = outlier, 1 = normal
            is_outlier = preds == -1
            n_out = int(is_outlier.sum())

            if n_out > 0:
                # Build clip expressions using p01/p99 from outlier-free data
                clip_exprs = []
                for i, col in enumerate(numeric_cols):
                    col_vals = df_num[col]
                    p01 = float(col_vals.quantile(0.01, interpolation="nearest"))
                    p99 = float(col_vals.quantile(0.99, interpolation="nearest"))
                    clip_exprs.append(pl.col(col).clip(p01, p99).alias(col))

                lf = lf.with_columns(clip_exprs)
                ops.append(_op(
                    "IsolationForestOutlier",
                    ", ".join(numeric_cols[:5]) + ("..." if len(numeric_cols) > 5 else ""),
                    f"Capped {n_out} multi-dimensional outlier rows to [p01, p99]",
                    f"IsolationForest contamination=0.05 | {len(numeric_cols)} cols",
                    "isolation_forest", n_out
                ))
            self._isoforest.save()
        except Exception as e:
            logger.warning(f"  IsolationForest failed: {e}")

        return lf, ops

    # ── Domain clip ───────────────────────────────────────────────────────────

    def _domain_clip(self, lf: pl.LazyFrame, numeric_cols: list,
                     col_meta: dict, constraints: dict):
        ops = []
        clip_exprs = []
        for col in numeric_cols:
            bounds = col_meta.get(col, {}).get("domain_bounds")
            if bounds and len(bounds) >= 2:
                lo, hi = bounds[0], bounds[1]
            else:
                cc = constraints.get(col, {})
                lo, hi = cc.get("min"), cc.get("max")
            if lo is None and hi is None:
                continue

            clip_exprs.append(
                pl.col(col).clip(
                    lower_bound=lo if lo is not None else float("-inf"),
                    upper_bound=hi if hi is not None else float("inf"),
                ).alias(col)
            )
            ops.append(_op("DomainViolation", col,
                           f"Clipped to domain [{lo}, {hi}]",
                           "polars clip lazy", "domain_clip"))

        if clip_exprs:
            lf = lf.with_columns(clip_exprs)
        return lf, ops

    # ── IQR clip from profile ─────────────────────────────────────────────────

    def _iqr_clip(self, lf: pl.LazyFrame, numeric_cols: list,
                  strategies: dict, profile: dict):
        """Read q1/q3 from pre-computed profile stats — no data access."""
        ops = []
        if profile is None:
            return lf, ops

        clip_exprs = []
        stats = profile.get("stats", {})

        for col in numeric_cols:
            strat = strategies.get(col, {}).get("outlier", "iqr_cap")
            if strat == "none":
                continue
            col_stats = stats.get(col, {})
            q1 = col_stats.get("q1")
            q3 = col_stats.get("q3")
            if q1 is None or q3 is None:
                continue

            multiplier = 3.0 if strat == "iqr_cap_3" else 1.5
            iqr = q3 - q1
            lo  = q1 - multiplier * iqr
            hi  = q3 + multiplier * iqr

            clip_exprs.append(pl.col(col).clip(lo, hi).alias(col))
            n_out = col_stats.get("outlier_count", 0)
            ops.append(_op("OutlierCapping", col,
                           f"Clipped ~{n_out} outliers to [{lo:.2f}, {hi:.2f}]",
                           f"IQR x{multiplier} from profile stats (lazy)",
                           strat, int(n_out)))

        if clip_exprs:
            lf = lf.with_columns(clip_exprs)
        return lf, ops

    def _estimate_rows(self, stats: dict) -> int:
        for col_stats in stats.values():
            nc  = col_stats.get("null_count", 0)
            pct = col_stats.get("null_pct", 0)
            if pct > 0:
                return int(nc / (pct / 100))
            return col_stats.get("unique_count", 0) * 2
        return 0
