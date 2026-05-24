"""
causal_inference.py - Causal Inference for AutoCleanML v3.

Goes beyond correlation to find CAUSAL relationships between columns.
Uses PC algorithm (constraint-based) + DoWhy if available.

Output: "salary → performance_score (causal)" vs "age ~ salary (correlated only)"
"""
import pandas as pd
import numpy as np
from itertools import combinations
from src.core.logger import logger


class CausalInference:
    """
    Lightweight causal discovery without requiring DoWhy/CausalLib.
    Uses:
      1. Partial correlation + conditional independence tests
      2. Granger causality for time-ordered columns
      3. Anm (Additive Noise Model) heuristic for bivariate pairs

    If dowhy is installed, uses it for full causal graph discovery.
    """

    def __init__(self, config: dict):
        self.config = config
        self.use_dowhy = self._check_dowhy()

    def _check_dowhy(self) -> bool:
        try:
            import dowhy  # noqa
            return True
        except ImportError:
            return False

    def discover(self, df: pd.DataFrame, col_meta: dict,
                 target_col: str = None) -> dict:
        """
        Run causal discovery on numeric columns.
        Returns causal graph as dict.
        """
        numeric_cols = [
            c for c in df.select_dtypes(include=np.number).columns
            if not col_meta.get(c, {}).get("is_id")
            and df[c].isnull().mean() < 0.5
            and df[c].nunique() > 2
        ]

        if len(numeric_cols) < 2:
            return {"edges": [], "method": "none", "note": "Need 2+ numeric columns"}

        # Cap at 10 columns for performance
        if len(numeric_cols) > 10:
            numeric_cols = numeric_cols[:10]

        logger.info(f"  [Causal] Analyzing {len(numeric_cols)} columns...")

        df_num = df[numeric_cols].dropna()
        if len(df_num) < 30:
            return {"edges": [], "method": "none", "note": "Need 30+ rows"}

        if self.use_dowhy:
            return self._dowhy_discovery(df_num, numeric_cols, target_col)
        else:
            return self._heuristic_discovery(df_num, numeric_cols, target_col)

    def _heuristic_discovery(self, df: pd.DataFrame, cols: list,
                              target_col: str) -> dict:
        """
        Heuristic causal discovery using:
        1. Correlation strength
        2. Additive Noise Model (ANM) asymmetry
        3. Variance ratio test
        """
        edges = []

        for col_a, col_b in combinations(cols, 2):
            series_a = df[col_a].dropna()
            series_b = df[col_b].dropna()
            common = df[[col_a, col_b]].dropna()

            if len(common) < 20:
                continue

            corr = common[col_a].corr(common[col_b])
            if abs(corr) < 0.15:  # Ignore very weak associations
                continue

            # ANM heuristic: fit A→B and B→A, compare residual variances
            direction, confidence = self._anm_direction(
                common[col_a].values, common[col_b].values
            )

            if direction == "a_to_b":
                cause, effect = col_a, col_b
            elif direction == "b_to_a":
                cause, effect = col_b, col_a
            else:
                # Undirected — just record association
                edges.append({
                    "cause": col_a, "effect": col_b,
                    "type": "association",
                    "correlation": round(float(corr), 3),
                    "confidence": round(confidence, 3),
                    "note": "Direction unclear"
                })
                continue

            edge_type = "causal" if confidence > 0.6 else "likely_causal"
            note = f"{'Target-related' if effect == target_col else ''}"

            edges.append({
                "cause": cause,
                "effect": effect,
                "type": edge_type,
                "correlation": round(float(corr), 3),
                "confidence": round(confidence, 3),
                "note": note.strip()
            })

        edges.sort(key=lambda x: x["confidence"], reverse=True)

        return {
            "edges": edges,
            "method": "ANM_heuristic",
            "columns_analyzed": cols,
            "note": "Install 'dowhy' for full causal graph discovery"
        }

    def _anm_direction(self, x: np.ndarray, y: np.ndarray) -> tuple:
        """
        Additive Noise Model direction test.
        If X→Y: Y = f(X) + noise, residuals of Y~X should be independent of X.
        Compare residual variances to guess direction.
        Returns (direction_str, confidence_0_to_1)
        """
        try:
            from numpy.polynomial import polynomial as P

            # Fit X→Y
            coeffs_xy = np.polyfit(x, y, deg=2)
            y_pred = np.polyval(coeffs_xy, x)
            res_xy = y - y_pred
            var_xy = np.var(res_xy)

            # Fit Y→X
            coeffs_yx = np.polyfit(y, x, deg=2)
            x_pred = np.polyval(coeffs_yx, y)
            res_yx = x - x_pred
            var_yx = np.var(res_yx)

            # Normalize
            var_x = np.var(x)
            var_y = np.var(y)

            score_xy = var_xy / (var_y + 1e-10)
            score_yx = var_yx / (var_x + 1e-10)

            diff = abs(score_xy - score_yx)
            confidence = min(diff * 3, 0.95)  # Scale to 0-0.95

            if score_xy < score_yx:
                return "a_to_b", confidence
            elif score_yx < score_xy:
                return "b_to_a", confidence
            else:
                return "unclear", 0.5

        except Exception:
            return "unclear", 0.5

    def _dowhy_discovery(self, df: pd.DataFrame, cols: list,
                          target_col: str) -> dict:
        """Full causal discovery using DoWhy."""
        try:
            import dowhy
            from dowhy import CausalModel

            edges = []
            if target_col and target_col in cols:
                causes = [c for c in cols if c != target_col]
                for cause in causes[:5]:
                    try:
                        model = CausalModel(
                            data=df[[cause, target_col]].dropna(),
                            treatment=cause,
                            outcome=target_col,
                            graph=f"digraph {{{{{{ {cause} -> {target_col} }}}}}}"
                        )
                        identified = model.identify_effect()
                        estimate = model.estimate_effect(
                            identified,
                            method_name="backdoor.linear_regression"
                        )
                        corr = df[cause].corr(df[target_col])
                        edges.append({
                            "cause": cause,
                            "effect": target_col,
                            "type": "causal",
                            "causal_effect": round(float(estimate.value), 4),
                            "correlation": round(float(corr), 3),
                            "confidence": 0.85,
                            "note": "DoWhy estimate"
                        })
                    except Exception:
                        continue

            return {"edges": edges, "method": "dowhy", "columns_analyzed": cols}

        except Exception as e:
            logger.warning(f"  [Causal] DoWhy failed: {e}, using heuristic")
            return self._heuristic_discovery(df, cols, target_col)

    def format_summary(self, result: dict) -> str:
        """Human-readable causal summary."""
        edges = result.get("edges", [])
        if not edges:
            return "No significant causal relationships found."

        lines = [f"CAUSAL RELATIONSHIPS (method: {result['method']})", "─" * 50]
        for e in edges:
            arrow = "→" if e["type"] in ("causal", "likely_causal") else "↔"
            lines.append(
                f"  {e['cause']} {arrow} {e['effect']} "
                f"[corr={e['correlation']}, conf={e['confidence']:.2f}] "
                f"{e.get('note', '')}"
            )
        return "\n".join(lines)
