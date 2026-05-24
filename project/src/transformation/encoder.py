"""
encoder.py  —  AutoCleanML v4  (strict lazy / zero full-collect)

For large files all encoding maps are built from df_sample (50 k rows).
OHE on large files falls back to label-encoding (no collect needed).
Every encode path that previously called lf.collect() now uses df_sample.
"""
from __future__ import annotations

import polars as pl
from src.core.logger import logger

NUMERIC_DTYPES = (
    pl.Int8, pl.Int16, pl.Int32, pl.Int64,
    pl.UInt8, pl.UInt16, pl.UInt32, pl.UInt64,
    pl.Float32, pl.Float64,
)

FORMAT_FIXES_LAZY = {
    "email":    lambda col: pl.col(col).str.to_lowercase().str.strip_chars(),
    "gender":   lambda col: pl.col(col).str.strip_chars().str.to_uppercase(),
    "category": lambda col: pl.col(col).str.strip_chars().str.to_uppercase(),
    "phone":    lambda col: pl.col(col).str.replace_all(r"[^\d+]", "", literal=False),
}


def _op(operation, column, action, details, method=None, rows=0):
    return dict(
        operation=operation, column=column, action=action,
        details=details, method=method, rows_affected=rows,
    )


class Encoder:
    def __init__(self, config: dict):
        self.config = config
        try:
            from models.classical.classical_models import TargetEncoder
            self._target_enc = TargetEncoder(smoothing=1.0)
        except Exception:
            self._target_enc = None

    # ------------------------------------------------------------------ #
    def encode(
        self,
        lf: pl.LazyFrame,
        col_meta: dict,
        target_col: str,
        df_sample: "pl.DataFrame | None" = None,
    ):
        """
        df_sample: 50 k-row profile sample.  When provided, ALL data-
                   dependent logic uses it — lf is never collected.
        """
        logger.info("  [Encoder] Starting encoding...")
        ops = []
        max_ohe = self.config.get("semantic", {}).get("max_cardinality_ohe", 10)
        max_lbl = self.config.get("semantic", {}).get("max_cardinality_label", 50)

        schema = lf.collect_schema()

        for col in list(schema.keys()):
            if col == target_col:
                continue
            cur_schema = lf.collect_schema()
            if col not in cur_schema:
                continue

            meta     = col_meta.get(col, {})
            sem_type = meta.get("semantic_type", "unknown")
            dtype    = cur_schema.get(col)

            if dtype != pl.Utf8:
                continue

            # Format standardisation (lazy expressions — free)
            if sem_type in FORMAT_FIXES_LAZY:
                lf = lf.with_columns(FORMAT_FIXES_LAZY[sem_type](col).alias(col))
                ops.append(_op(
                    "FormatStandardize", col,
                    f"Standardised {sem_type} format", "polars str lazy",
                ))

            if not meta.get("is_categorical") and sem_type not in (
                "category", "gender", "boolean"
            ):
                continue

            n_unique = meta.get("unique_count", 999)

            if meta.get("is_boolean") or n_unique == 2:
                lf, col_ops = self._encode_binary(lf, col, df_sample)
                ops.extend(col_ops)

            elif n_unique <= max_ohe:
                if df_sample is not None:
                    # Large file: OHE requires a full collect — use label instead
                    lf, col_ops = self._encode_label(lf, col, n_unique)
                    ops.extend(col_ops)
                else:
                    lf, col_ops = self._encode_onehot_small(lf, col, n_unique)
                    ops.extend(col_ops)
                schema = lf.collect_schema()

            elif n_unique <= max_lbl:
                lf, col_ops = self._encode_label(lf, col, n_unique)
                ops.extend(col_ops)

            else:
                cur_schema = lf.collect_schema()
                has_target = (
                    target_col and target_col in cur_schema
                    and cur_schema.get(target_col) in NUMERIC_DTYPES
                )
                if (
                    self._target_enc
                    and self._target_enc.should_use(n_unique, target_col)
                    and has_target
                ):
                    lf, col_ops = self._encode_target(
                        lf, col, target_col, n_unique, df_sample
                    )
                else:
                    lf, col_ops = self._encode_frequency(lf, col, n_unique, df_sample)
                ops.extend(col_ops)

        logger.info("  [Encoder] Done")
        return lf, ops

    # ------------------------------------------------------------------ #
    # Internal helpers — all use df_sample when provided
    # ------------------------------------------------------------------ #

    def _get_series(
        self,
        lf: pl.LazyFrame,
        col: str,
        df_sample: "pl.DataFrame | None",
    ) -> pl.Series:
        """Return a Series for col — from sample (safe) or collect (small files)."""
        if df_sample is not None and col in df_sample.columns:
            return df_sample[col]
        # Only reached for small files where collect is safe
        return lf.select(col).collect()[col]

    def _encode_binary(
        self,
        lf: pl.LazyFrame,
        col: str,
        df_sample: "pl.DataFrame | None",
    ):
        try:
            series  = self._get_series(lf, col, df_sample)
            uniques = series.drop_nulls().unique().to_list()
            if len(uniques) >= 2:
                v0, v1 = str(uniques[0]), str(uniques[1])
                lf = lf.with_columns(
                    pl.when(pl.col(col) == v0).then(pl.lit(0))
                    .when(pl.col(col) == v1).then(pl.lit(1))
                    .otherwise(None)
                    .cast(pl.Int8)
                    .alias(col)
                )
                return lf, [_op(
                    "BinaryEncoding", col, f"{v0}→0, {v1}→1",
                    "polars when/then lazy", "polars_binary",
                )]
        except Exception as exc:
            logger.debug(f"  Binary encode failed for {col}: {exc}")
        return lf, []

    def _encode_onehot_small(self, lf: pl.LazyFrame, col: str, n_unique: int):
        """OHE for small files only — requires collect."""
        try:
            df  = lf.collect()
            dum = df.to_dummies(columns=[col], drop_first=True)
            lf  = dum.lazy()
            return lf, [_op(
                "OneHotEncoding", col, f"→ {n_unique - 1} indicator columns",
                f"polars to_dummies cardinality={n_unique}", "polars_dummies",
            )]
        except Exception as exc:
            logger.debug(f"  OHE failed for {col}: {exc}")
        return lf, []

    def _encode_label(self, lf: pl.LazyFrame, col: str, n_unique: int):
        """Fully lazy — works for any file size."""
        lf = lf.with_columns(
            pl.col(col).cast(pl.Categorical).cast(pl.Int32).alias(col)
        )
        return lf, [_op(
            "LabelEncoding", col,
            f"Encoded {n_unique} categories as integers",
            "polars Categorical→Int32 lazy", "polars_categorical_cast",
        )]

    def _encode_frequency(
        self,
        lf: pl.LazyFrame,
        col: str,
        n_unique: int,
        df_sample: "pl.DataFrame | None",
    ):
        """Build frequency map from sample (large) or full column (small)."""
        try:
            series   = self._get_series(lf, col, df_sample)
            n        = max(len(series), 1)
            vc       = series.value_counts(sort=True)
            freq_map = {str(row[0]): row[1] / n for row in vc.iter_rows()}

            expr = pl.lit(None, dtype=pl.Float64)
            for val, freq in freq_map.items():
                expr = pl.when(pl.col(col) == val).then(pl.lit(freq)).otherwise(expr)
            lf = lf.with_columns(expr.alias(col))
            return lf, [_op(
                "FrequencyEncoding", col,
                f"Encoded {n_unique} categories as frequencies",
                "when/then chain (sample-built map)", "polars_frequency",
            )]
        except Exception as exc:
            logger.debug(f"  Frequency encode failed for {col}: {exc}")
        return lf, []

    def _encode_target(
        self,
        lf: pl.LazyFrame,
        col: str,
        target_col: str,
        n_unique: int,
        df_sample: "pl.DataFrame | None",
    ):
        """Build target mean map from sample (large) or two columns (small)."""
        try:
            if df_sample is not None and col in df_sample.columns \
                    and target_col in df_sample.columns:
                feat   = df_sample[col]
                target = df_sample[target_col]
            else:
                # Small file — collecting two columns is cheap
                df_two = lf.select([col, target_col]).collect()
                feat   = df_two[col]
                target = df_two[target_col]

            global_mean = float(target.mean())
            smoothing   = 1.0
            enc_map: dict[str, float] = {}
            for category in feat.drop_nulls().unique().to_list():
                mask     = feat == str(category)
                n        = int(mask.sum())
                cat_mean = float(target.filter(mask).mean()) if n else global_mean
                enc_map[str(category)] = (n * cat_mean + smoothing * global_mean) / (
                    n + smoothing
                )

            expr = pl.lit(global_mean, dtype=pl.Float64)
            for val, encoded in enc_map.items():
                expr = pl.when(pl.col(col) == val).then(pl.lit(encoded)).otherwise(expr)
            lf = lf.with_columns(expr.alias(col))
            return lf, [_op(
                "TargetEncoding", col,
                f"Encoded {n_unique} categories (sample-built map)",
                f"target={target_col} smoothing={smoothing}",
                "polars_target_enc",
            )]
        except Exception as exc:
            logger.debug(f"  TargetEncoder failed for {col}: {exc}")
            return self._encode_frequency(lf, col, n_unique, df_sample)
