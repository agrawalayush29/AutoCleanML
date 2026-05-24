"""
outlier_processor.py  —  AutoCleanML v4  (strict lazy / zero full-collect)

Large files (df_sample provided):
  - IsolationForest fits on df_sample only — lf never collected
  - IQR clips built from profile stats — zero data reads
  - Domain clips built from constraints — zero data reads

Small files (df_sample = None):
  - Collecting numeric subset to fit IsolationForest is safe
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


class OutlierProcessor:
    def __init__(self, config: dict, strategy_selector=None):
        self.config = config
        try:
            from models.classical.classical_models import IsolationForestDetector
            self._isoforest = IsolationForestDetector(contamination=0.05)
        except Exception:
            self._isoforest = None

    def process(
        self,
        lf: pl.LazyFrame,
        col_meta: dict,
        strategies: dict,
        constraints: dict,
        profile: dict | None = None,
        df_sample: "pl.DataFrame | None" = None,
    ):
        ops    = []
        schema = lf.collect_schema()
        numeric_cols = [
            c for c in schema
            if schema[c] in NUMERIC_DTYPES
            and not col_meta.get(c, {}).get("is_id")
            and not col_meta.get(c, {}).get("is_boolean")
        ]
        if not numeric_cols:
            return lf, ops

        logger.info(
            f"  [Outlier] Running IsolationForest pass ({len(numeric_cols)} numeric cols)..."
        )
        lf, ops1 = self._isolation_forest_pass(lf, numeric_cols, profile, df_sample)
        ops.extend(ops1)

        logger.info("  [Outlier] Applying domain clips...")
        lf, ops2 = self._domain_clip(lf, numeric_cols, col_meta, constraints)
        ops.extend(ops2)

        logger.info("  [Outlier] Applying IQR clips from profile stats...")
        lf, ops3 = self._iqr_clip(lf, numeric_cols, strategies, profile)
        ops.extend(ops3)

        logger.info("  [Outlier] Done")
        return lf, ops

    def _isolation_forest_pass(
        self,
        lf: pl.LazyFrame,
        numeric_cols: list,
        profile: dict | None,
        df_sample: "pl.DataFrame | None",
    ):
        ops = []
        if self._isoforest is None or profile is None:
            return lf, ops

        stats      = profile.get("stats", {})
        n_rows_est = self._estimate_rows(stats)

        if not self._isoforest.should_use(
            n_rows=n_rows_est, n_numeric_cols=len(numeric_cols)
        ):
            return lf, ops

        try:
            if df_sample is not None:
                # Large file: fit on sample — lf never collected
                available = [c for c in numeric_cols if c in df_sample.columns]
                df_num    = df_sample.select(available)
                logger.info(
                    f"  [IsoForest] Fitting on profile sample ({len(df_num):,} rows)"
                )
            else:
                # Small file: collect the numeric subset only
                df_num = lf.select(numeric_cols).collect()

            from sklearn.ensemble import IsolationForest

            arr   = df_num.to_numpy()
            model = IsolationForest(contamination=0.05, random_state=42, n_jobs=-1)
            preds = model.fit_predict(arr)
            n_out = int((preds == -1).sum())

            if n_out > 0:
                clip_exprs = []
                for col in df_num.columns:
                    p01 = float(df_num[col].quantile(0.01, interpolation="nearest"))
                    p99 = float(df_num[col].quantile(0.99, interpolation="nearest"))
                    clip_exprs.append(pl.col(col).clip(p01, p99).alias(col))
                lf = lf.with_columns(clip_exprs)
                ops.append(_op(
                    "IsolationForestOutlier",
                    ", ".join(numeric_cols[:5]) + ("..." if len(numeric_cols) > 5 else ""),
                    f"Capped ~{n_out} outlier rows to [p01, p99] (fitted on sample)",
                    f"IsolationForest contamination=0.05 | {len(numeric_cols)} cols",
                    "isolation_forest", n_out,
                ))
        except Exception as exc:
            logger.warning(f"  IsolationForest failed: {exc}")
        return lf, ops

    def _domain_clip(
        self,
        lf: pl.LazyFrame,
        numeric_cols: list,
        col_meta: dict,
        constraints: dict,
    ):
        ops        = []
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
            lo_val = lo if lo is not None else float("-inf")
            hi_val = hi if hi is not None else float("inf")
            clip_exprs.append(pl.col(col).clip(lo_val, hi_val).alias(col))
            ops.append(_op(
                "DomainViolation", col, f"Clipped to [{lo}, {hi}]",
                "polars clip lazy", "domain_clip",
            ))
        if clip_exprs:
            lf = lf.with_columns(clip_exprs)
        return lf, ops

    def _iqr_clip(
        self,
        lf: pl.LazyFrame,
        numeric_cols: list,
        strategies: dict,
        profile: dict | None,
    ):
        """IQR bounds from profile stats — zero data reads."""
        ops = []
        if profile is None:
            return lf, ops
        clip_exprs = []
        stats      = profile.get("stats", {})
        for col in numeric_cols:
            strat = strategies.get(col, {}).get("outlier", "iqr_cap")
            if strat == "none":
                continue
            cs = stats.get(col, {})
            q1 = cs.get("q1")
            q3 = cs.get("q3")
            if q1 is None or q3 is None:
                continue
            multiplier = 3.0 if strat == "iqr_cap_3" else 1.5
            iqr        = q3 - q1
            lo, hi     = q1 - multiplier * iqr, q3 + multiplier * iqr
            clip_exprs.append(pl.col(col).clip(lo, hi).alias(col))
            n_out = cs.get("outlier_count", 0)
            ops.append(_op(
                "OutlierCapping", col,
                f"Clipped ~{n_out} outliers to [{lo:.2f}, {hi:.2f}]",
                f"IQR x{multiplier} from profile stats (lazy)",
                strat, int(n_out),
            ))
        if clip_exprs:
            lf = lf.with_columns(clip_exprs)
        return lf, ops

    def _estimate_rows(self, stats: dict) -> int:
        for cs in stats.values():
            pct = cs.get("null_pct", 0)
            nc  = cs.get("null_count", 0)
            if pct > 0:
                return int(nc / (pct / 100))
        return 0
