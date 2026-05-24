"""
encoder.py - Native Polars encoding. Returns pl.LazyFrame. (v4)
No from_pandas/to_pandas.

TargetEncoder: needs target column values → collects two Series as numpy arrays only.
OHE: uses pl.get_dummies() — fully lazy-compatible via with_columns.
Label/frequency: pure Polars lazy expressions.
"""
import polars as pl
from src.core.logger import logger

NUMERIC_DTYPES = (
    pl.Int8, pl.Int16, pl.Int32, pl.Int64,
    pl.UInt8, pl.UInt16, pl.UInt32, pl.UInt64,
    pl.Float32, pl.Float64,
)

FORMAT_FIXES_LAZY = {
    "email":    lambda col: pl.col(col).str.to_lowercase().str.strip_chars(),
    "gender":   lambda col: pl.col(col).str.strip_chars().str.to_titlecase(),
    "category": lambda col: pl.col(col).str.strip_chars().str.to_titlecase(),
    "phone":    lambda col: pl.col(col).str.replace_all(r"[^\d+]", "", literal=False),
}


def _op(operation, column, action, details, method=None, rows=0):
    return dict(operation=operation, column=column, action=action,
                details=details, method=method, rows_affected=rows)


class Encoder:
    def __init__(self, config: dict):
        self.config = config
        try:
            from models.classical.classical_models import TargetEncoder
            self._target_enc = TargetEncoder(smoothing=1.0)
        except Exception:
            self._target_enc = None

    def encode(self, lf: pl.LazyFrame, col_meta: dict, target_col: str):
        ops = []
        schema = lf.schema
        max_ohe = self.config.get("semantic", {}).get("max_cardinality_ohe", 10)
        max_lbl = self.config.get("semantic", {}).get("max_cardinality_label", 50)

        for col in list(schema.keys()):
            if col == target_col or col not in lf.schema:
                continue
            meta     = col_meta.get(col, {})
            sem_type = meta.get("semantic_type", "unknown")
            dtype    = lf.schema.get(col)

            if dtype != pl.Utf8:
                continue

            # Format standardization (lazy string expressions)
            if sem_type in FORMAT_FIXES_LAZY:
                lf = lf.with_columns(
                    FORMAT_FIXES_LAZY[sem_type](col).alias(col)
                )
                ops.append(_op("FormatStandardize", col,
                               f"Standardized {sem_type} format",
                               f"polars str lazy", "polars_str_lazy"))
                schema = lf.schema

            # Only encode categoricals
            if not meta.get("is_categorical") and sem_type not in ("category", "gender", "boolean"):
                continue

            # n_unique from pre-computed profile (avoids collect)
            n_unique = col_meta.get(col, {}).get("unique_count", 999)

            if meta.get("is_boolean") or n_unique == 2:
                lf, col_ops = self._encode_binary(lf, col)
                ops.extend(col_ops)

            elif n_unique <= max_ohe:
                lf, col_ops = self._encode_onehot(lf, col, n_unique)
                ops.extend(col_ops)

            elif n_unique <= max_lbl:
                lf, col_ops = self._encode_label(lf, col, n_unique)
                ops.extend(col_ops)

            else:
                # High cardinality: TargetEncoder if target available, else frequency
                if (self._target_enc
                        and self._target_enc.should_use(n_unique, target_col)
                        and target_col in lf.schema
                        and lf.schema[target_col] in NUMERIC_DTYPES):
                    lf, col_ops = self._encode_target(lf, col, target_col, n_unique)
                else:
                    lf, col_ops = self._encode_frequency(lf, col, n_unique)
                ops.extend(col_ops)

            schema = lf.schema  # refresh after structural changes (e.g. OHE adds columns)

        return lf, ops

    # ── Encoders ──────────────────────────────────────────────────────────────

    def _encode_binary(self, lf: pl.LazyFrame, col: str):
        """Map first two unique values to 0/1 using lazy when/then."""
        # Need the two unique values — collect just this column
        try:
            uniques = lf.select(pl.col(col).drop_nulls().unique()).collect()[col].to_list()
            if len(uniques) >= 2:
                v0, v1 = str(uniques[0]), str(uniques[1])
                lf = lf.with_columns(
                    pl.when(pl.col(col) == v0).then(0)
                    .when(pl.col(col) == v1).then(1)
                    .otherwise(None)
                    .cast(pl.Int8)
                    .alias(col)
                )
                return lf, [_op("BinaryEncoding", col, f"{v0}->0, {v1}->1",
                                "polars when/then lazy", "polars_binary")]
        except Exception as e:
            logger.debug(f"  Binary encode failed for {col}: {e}")
        return lf, []

    def _encode_onehot(self, lf: pl.LazyFrame, col: str, n_unique: int):
        """
        One-hot encoding. pl.get_dummies() works on a DataFrame, so we must
        collect → get_dummies → re-wrap as LazyFrame. Happens only for low-cardinality
        columns (≤ 10 unique values by default).
        """
        try:
            df = lf.collect()
            dummies = df.to_dummies(columns=[col], drop_first=True)
            new_cols = [c for c in dummies.columns if c not in df.columns or c == col]
            lf = dummies.lazy()
            return lf, [_op("OneHotEncoding", col,
                            f"→ {n_unique - 1} indicator columns",
                            f"polars get_dummies cardinality={n_unique}",
                            "polars_dummies")]
        except Exception as e:
            logger.debug(f"  OHE failed for {col}: {e}")
        return lf, []

    def _encode_label(self, lf: pl.LazyFrame, col: str, n_unique: int):
        """Label encoding via Polars Categorical → Int32 cast (lazy)."""
        lf = lf.with_columns(
            pl.col(col).cast(pl.Categorical).cast(pl.Int32).alias(col)
        )
        return lf, [_op("LabelEncoding", col,
                         f"Encoded {n_unique} categories as integers",
                         "polars Categorical→Int32 lazy",
                         "polars_categorical_cast")]

    def _encode_frequency(self, lf: pl.LazyFrame, col: str, n_unique: int):
        """
        Frequency encoding: replace each value with its relative frequency.
        Collect just this column to build the frequency map, then inject as
        a lazy replace expression.
        """
        try:
            series = lf.select(col).collect()[col]
            n = len(series)
            vc = series.value_counts(sort=True)
            freq_map = {str(row[0]): row[1] / n for row in vc.iter_rows()}

            lf = lf.with_columns(
                pl.col(col).replace(freq_map, default=None)
                           .cast(pl.Float64)
                           .alias(col)
            )
            return lf, [_op("FrequencyEncoding", col,
                             f"Encoded {n_unique} categories as frequencies",
                             "polars replace lazy", "polars_frequency")]
        except Exception as e:
            logger.debug(f"  Frequency encode failed for {col}: {e}")
        return lf, []

    def _encode_target(self, lf: pl.LazyFrame, col: str,
                       target_col: str, n_unique: int):
        """
        Target mean encoding. Collects two Series (feature + target) as numpy arrays.
        Builds frequency map → lazy replace expression.
        """
        try:
            df_two = lf.select([col, target_col]).collect()
            feat   = df_two[col]
            target = df_two[target_col]

            global_mean = float(target.mean())
            smoothing   = 1.0
            enc_map = {}
            for category in feat.drop_nulls().unique().to_list():
                mask     = feat == str(category)
                n        = int(mask.sum())
                cat_mean = float(target.filter(mask).mean())
                enc_map[str(category)] = (n * cat_mean + smoothing * global_mean) / (n + smoothing)

            lf = lf.with_columns(
                pl.col(col).replace(enc_map, default=global_mean)
                           .cast(pl.Float64)
                           .alias(col)
            )
            self._target_enc.encoding_map = enc_map
            self._target_enc.global_mean  = global_mean
            self._target_enc.save()

            return lf, [_op("TargetEncoding", col,
                             f"Encoded {n_unique} categories as smoothed target means",
                             f"target={target_col} smoothing={smoothing} (polars lazy)",
                             "polars_target_enc")]
        except Exception as e:
            logger.debug(f"  TargetEncoder failed for {col}: {e}")
            return self._encode_frequency(lf, col, n_unique)
