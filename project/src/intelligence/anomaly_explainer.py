"""
anomaly_explainer.py - Explains WHY a data point is anomalous (v3.2)

Polars benefits:
  - quantile(), mean(), std() computed in Rust for large columns
  - filter() for finding outlier rows is vectorized
  - Falls back to pandas if Polars unavailable
"""
import pandas as pd
import numpy as np
from src.core.logger import logger

try:
    import polars as pl
    POLARS_AVAILABLE = True
except ImportError:
    POLARS_AVAILABLE = False

POLARS_NUMERIC_TYPES = (
    pl.Int8, pl.Int16, pl.Int32, pl.Int64,
    pl.UInt8, pl.UInt16, pl.UInt32, pl.UInt64,
    pl.Float32, pl.Float64
) if POLARS_AVAILABLE else ()


class AnomalyExplainer:
    def __init__(self, config: dict, llm_enhancer=None):
        self.config = config
        self.llm = llm_enhancer
        self.use_polars = POLARS_AVAILABLE and config.get("performance", {}).get("use_polars", True)
        self.use_llm = (
            config.get("intelligence", {}).get("use_llm", False)
            and llm_enhancer is not None
            and getattr(llm_enhancer, "available", False)
        )

    def explain_outliers(self, df: pd.DataFrame, col_meta: dict,
                          operation_log: list) -> list:
        """For each outlier operation, generate a human-readable explanation."""
        explanations = []
        outlier_ops = [
            o for o in operation_log
            if o.get("operation") in ("OutlierCapping", "DomainViolation", "OutlierFlagged")
            and o.get("rows_affected", 0) > 0
        ]

        for op in outlier_ops[:10]:  # Cap at 10 to avoid slowdown
            col = op["column"]
            if col not in df.columns:
                continue
            if not pd.api.types.is_numeric_dtype(df[col]):
                continue

            explanation = self._explain_column_outliers(df, col, col_meta, op)
            if explanation:
                explanations.append(explanation)

        return explanations

    def _explain_column_outliers(self, df: pd.DataFrame, col: str,
                                  col_meta: dict, op: dict) -> dict:
        """Generate explanation for outliers in a single column."""
        if self.use_polars:
            return self._explain_polars(df, col, col_meta, op)
        return self._explain_pandas(df, col, col_meta, op)

    def _explain_polars(self, df: pd.DataFrame, col: str,
                         col_meta: dict, op: dict) -> dict:
        """Use Polars for fast stats computation then explain."""
        try:
            df_pl = pl.from_pandas(df)
            if col not in df_pl.columns or df_pl[col].dtype not in POLARS_NUMERIC_TYPES:
                return self._explain_pandas(df, col, col_meta, op)

            series = df_pl[col].drop_nulls()
            if len(series) < 5:
                return None

            mean = float(series.mean())
            std_val = float(series.std()) if len(series) > 1 else 0.0
            q1 = float(series.quantile(0.25, interpolation="nearest"))
            q3 = float(series.quantile(0.75, interpolation="nearest"))
            iqr = q3 - q1
            bounds = col_meta.get(col, {}).get("domain_bounds")

            upper_fence = q3 + 3 * iqr
            lower_fence = q1 - 3 * iqr

            # Find outlier rows using Polars filter
            outlier_mask = (df_pl[col].is_not_null()) & (
                (df_pl[col] > upper_fence) | (df_pl[col] < lower_fence)
            )
            if bounds and len(bounds) >= 2:
                outlier_mask = outlier_mask | (
                    (df_pl[col].is_not_null()) & (
                        (df_pl[col] > bounds[1]) | (df_pl[col] < bounds[0])
                    )
                )

            outlier_rows_pl = df_pl.filter(outlier_mask)
            if len(outlier_rows_pl) == 0:
                return None

            # Find most extreme using Polars abs difference from mean
            extreme_vals = outlier_rows_pl[col].drop_nulls()
            if len(extreme_vals) == 0:
                return None

            extreme_val = float(extreme_vals[(extreme_vals - mean).abs().arg_max()])
            z_score = (extreme_val - mean) / std_val if std_val > 0 else 0

            stat_context = (
                f"Column '{col}': mean={mean:.2f}, std={std_val:.2f}, "
                f"normal range=[{lower_fence:.2f}, {upper_fence:.2f}]"
            )
            if bounds:
                stat_context += f", domain bounds={bounds}"

            # Cross-column context using Polars
            cross_context = self._cross_column_context_polars(df_pl, outlier_rows_pl, col, col_meta)

            heuristic_explanation = (
                f"'{col}' = {extreme_val:.2f} is {abs(z_score):.1f}sigma "
                f"{'above' if z_score > 0 else 'below'} mean ({mean:.2f}). "
            )
            if cross_context:
                heuristic_explanation += f"Same row also shows: {cross_context}."

            llm_explanation = ""
            if self.use_llm:
                llm_explanation = self._llm_explain(col, extreme_val, mean, std_val, z_score, cross_context)

            return {
                "column": col,
                "operation": op["operation"],
                "n_outliers": op.get("rows_affected", 0),
                "most_extreme_value": extreme_val,
                "z_score": round(z_score, 2),
                "statistical_context": stat_context,
                "explanation": llm_explanation or heuristic_explanation,
                "cross_column_context": cross_context,
            }

        except Exception as e:
            logger.debug(f"  Polars anomaly explain failed for {col}: {e}")
            return self._explain_pandas(df, col, col_meta, op)

    def _cross_column_context_polars(self, df_pl, outlier_rows_pl, focus_col: str, col_meta: dict) -> str:
        """Look for other unusual values in outlier rows using Polars."""
        notable = []
        try:
            numeric_cols = [
                c for c in df_pl.columns
                if c != focus_col and df_pl[c].dtype in POLARS_NUMERIC_TYPES
            ]
            for col in numeric_cols[:5]:
                series = df_pl[col].drop_nulls()
                if len(series) < 5:
                    continue
                mean = float(series.mean())
                std_val = float(series.std()) if len(series) > 1 else 0.0
                if std_val == 0:
                    continue
                # Get value from first outlier row
                val_series = outlier_rows_pl[col].drop_nulls()
                if len(val_series) == 0:
                    continue
                val = float(val_series[0])
                z = (val - mean) / std_val
                if abs(z) > 2.0:
                    direction = "high" if z > 0 else "low"
                    notable.append(f"{col}={val:.2f} (unusually {direction})")
        except Exception:
            pass
        return ", ".join(notable[:3])

    def _explain_pandas(self, df: pd.DataFrame, col: str,
                         col_meta: dict, op: dict) -> dict:
        """Pandas fallback."""
        series = df[col].dropna()
        if len(series) < 5:
            return None

        mean = series.mean()
        std_val = series.std()
        q1 = series.quantile(0.25)
        q3 = series.quantile(0.75)
        iqr = q3 - q1
        bounds = col_meta.get(col, {}).get("domain_bounds")

        upper_fence = q3 + 3 * iqr
        lower_fence = q1 - 3 * iqr
        outlier_rows = df[
            df[col].notna() & (
                (df[col] > upper_fence) | (df[col] < lower_fence) |
                (bounds and ((df[col] > bounds[1]) | (df[col] < bounds[0])))
            )
        ]
        if len(outlier_rows) == 0:
            return None

        stat_context = (
            f"Column '{col}': mean={mean:.2f}, std={std_val:.2f}, "
            f"normal range=[{lower_fence:.2f}, {upper_fence:.2f}]"
        )
        if bounds:
            stat_context += f", domain bounds={bounds}"

        extreme_idx = (outlier_rows[col] - mean).abs().idxmax()
        extreme_val = float(outlier_rows.loc[extreme_idx, col])
        z_score = (extreme_val - mean) / std_val if std_val > 0 else 0

        cross_context = self._cross_column_context_pandas(df, extreme_idx, col, col_meta)

        heuristic_explanation = (
            f"'{col}' = {extreme_val:.2f} is {abs(z_score):.1f}sigma "
            f"{'above' if z_score > 0 else 'below'} mean ({mean:.2f}). "
        )
        if cross_context:
            heuristic_explanation += f"Same row also shows: {cross_context}."

        llm_explanation = ""
        if self.use_llm:
            llm_explanation = self._llm_explain(col, extreme_val, mean, std_val, z_score, cross_context)

        return {
            "column": col,
            "operation": op["operation"],
            "n_outliers": op.get("rows_affected", 0),
            "most_extreme_value": extreme_val,
            "z_score": round(z_score, 2),
            "statistical_context": stat_context,
            "explanation": llm_explanation or heuristic_explanation,
            "cross_column_context": cross_context,
        }

    def _cross_column_context_pandas(self, df: pd.DataFrame, row_idx,
                                      focus_col: str, col_meta: dict) -> str:
        notable = []
        row = df.loc[row_idx]
        for col in df.select_dtypes(include=np.number).columns:
            if col == focus_col:
                continue
            series = df[col].dropna()
            if len(series) < 5:
                continue
            val = row.get(col)
            if pd.isna(val):
                continue
            z = (val - series.mean()) / series.std() if series.std() > 0 else 0
            if abs(z) > 2.0:
                direction = "high" if z > 0 else "low"
                notable.append(f"{col}={val:.2f} (unusually {direction})")
        return ", ".join(notable[:3])

    def _llm_explain(self, col: str, val: float, mean: float, std_val: float,
                      z_score: float, cross_context: str) -> str:
        prompt = (
            f"In a dataset, the column '{col}' has value {val:.2f}, "
            f"which is {abs(z_score):.1f} standard deviations "
            f"{'above' if z_score > 0 else 'below'} the mean ({mean:.2f}). "
        )
        if cross_context:
            prompt += f"Other values in this row: {cross_context}. "
        prompt += "In one sentence, explain why this data point is anomalous."

        try:
            return self.llm.infer(prompt) if hasattr(self.llm, "infer") else ""
        except Exception:
            return ""

    def format_report(self, explanations: list) -> str:
        if not explanations:
            return "No significant anomalies detected."

        lines = [f"ANOMALY EXPLANATIONS ({len(explanations)} columns)", "-" * 60]
        for exp in explanations:
            lines += [
                f"\n  Column: {exp['column']}",
                f"  Issue:  {exp['operation']} - {exp['n_outliers']} values affected",
                f"  Extreme value: {exp['most_extreme_value']:.2f} (z={exp['z_score']})",
                f"  Explanation: {exp['explanation']}",
            ]
        return "\n".join(lines)
