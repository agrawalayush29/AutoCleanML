"""
visualizer.py - Generates before/after visualizations (v3.2)

Polars benefits:
  - null_count() computed in parallel for missing values chart
  - select_dtypes equivalent using Polars dtype filtering
  - to_numpy() for zero-copy array extraction for matplotlib
  - Falls back to pandas if Polars unavailable
"""
import pandas as pd
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from pathlib import Path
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


class Visualizer:
    def __init__(self, config: dict, output_dir: Path):
        self.config = config
        self.output_dir = output_dir
        self.use_polars = POLARS_AVAILABLE and config.get("performance", {}).get("use_polars", True)

    def generate_all(self, df_before, df_after, col_meta, viz_dir: Path):
        if not self.config.get("output", {}).get("save_visualizations", True):
            return
        self._missing_values(df_before, df_after, viz_dir)
        self._shape_comparison(df_before, df_after, viz_dir)
        self._distributions(df_before, df_after, col_meta, viz_dir)
        self._correlation_heatmap(df_after, viz_dir)

    def _missing_values(self, before, after, viz_dir):
        """Missing values bar chart — uses Polars null_count() if available."""
        try:
            if self.use_polars:
                b_pl = pl.from_pandas(before)
                a_pl = pl.from_pandas(after)
                n_b, n_a = len(b_pl), len(a_pl)

                null_b = b_pl.null_count().row(0)
                b_pcts = {col: cnt / max(n_b, 1) * 100
                          for col, cnt in zip(b_pl.columns, null_b)}

                null_a = a_pl.null_count().row(0)
                a_pcts = {col: cnt / max(n_a, 1) * 100
                          for col, cnt in zip(a_pl.columns, null_a)}

                b_series = pd.Series(b_pcts).sort_values()
                # Align after to before columns
                a_series = pd.Series({c: a_pcts.get(c, 0) for c in before.columns}).sort_values()
            else:
                b_series = (before.isnull().mean() * 100).sort_values()
                a_series = after.reindex(columns=before.columns).isnull().mean() * 100

            fig, axes = plt.subplots(1, 2, figsize=(14, 6))
            fig.suptitle("Missing Values: Before vs After", fontsize=13, fontweight="bold")
            b_series.plot(kind="barh", ax=axes[0], color="#e74c3c", alpha=0.7)
            axes[0].set_title("Before")
            axes[0].axvline(60, color="black", ls="--", alpha=0.5, label="60% threshold")
            axes[0].legend()
            a_series[a_series.index.isin(after.columns)].plot(kind="barh", ax=axes[1], color="#2ecc71", alpha=0.7)
            axes[1].set_title("After")
            plt.tight_layout()
            plt.savefig(viz_dir / "missing_values.png", dpi=120, bbox_inches="tight")
            plt.close()
        except Exception as e:
            logger.warning(f"Missing values plot failed: {e}")

    def _shape_comparison(self, before, after, viz_dir):
        try:
            labels = ["Rows", "Columns"]
            bv = [len(before), len(before.columns)]
            av = [len(after), len(after.columns)]
            x = np.arange(2)
            w = 0.35
            fig, ax = plt.subplots(figsize=(7, 5))
            b1 = ax.bar(x - w/2, bv, w, label="Before", color="#e74c3c", alpha=0.7)
            b2 = ax.bar(x + w/2, av, w, label="After", color="#2ecc71", alpha=0.7)
            ax.set_xticks(x)
            ax.set_xticklabels(labels)
            ax.set_title("Shape Before vs After", fontweight="bold")
            ax.legend()
            for bar in list(b1) + list(b2):
                h = bar.get_height()
                ax.annotate(f"{int(h):,}", (bar.get_x() + bar.get_width()/2, h),
                            xytext=(0, 3), textcoords="offset points", ha="center", fontsize=9)
            plt.tight_layout()
            plt.savefig(viz_dir / "shape_comparison.png", dpi=120, bbox_inches="tight")
            plt.close()
        except Exception as e:
            logger.warning(f"Shape comparison plot failed: {e}")

    def _distributions(self, before, after, col_meta, viz_dir):
        """Distribution histograms — uses Polars to_numpy() for fast array extraction."""
        try:
            if self.use_polars:
                b_pl = pl.from_pandas(before)
                a_pl = pl.from_pandas(after)
                num_cols = [
                    c for c in b_pl.columns
                    if c in a_pl.columns
                    and b_pl[c].dtype in POLARS_NUMERIC_TYPES
                    and a_pl[c].dtype in POLARS_NUMERIC_TYPES
                    and col_meta.get(c, {}).get("is_numeric", False)
                ][:6]
            else:
                num_cols = [
                    c for c in before.columns
                    if c in after.columns and
                    pd.api.types.is_numeric_dtype(before[c]) and
                    pd.api.types.is_numeric_dtype(after[c]) and
                    col_meta.get(c, {}).get("is_numeric", False)
                ][:6]

            if not num_cols:
                return

            n = len(num_cols)
            fig, axes = plt.subplots(n, 2, figsize=(12, max(3*n, 4)))
            if n == 1:
                axes = np.array([axes])
            fig.suptitle("Distributions Before vs After", fontsize=12, fontweight="bold")

            for i, col in enumerate(num_cols):
                if self.use_polars:
                    # to_numpy() is zero-copy for contiguous Polars arrays
                    b_arr = b_pl[col].drop_nulls().to_numpy()
                    a_arr = a_pl[col].drop_nulls().to_numpy()
                    axes[i][0].hist(b_arr, bins=30, color="#e74c3c", alpha=0.6)
                    axes[i][1].hist(a_arr, bins=30, color="#2ecc71", alpha=0.6)
                else:
                    before[col].dropna().hist(ax=axes[i][0], bins=30, color="#e74c3c", alpha=0.6)
                    after[col].dropna().hist(ax=axes[i][1], bins=30, color="#2ecc71", alpha=0.6)
                axes[i][0].set_title(f"{col} - Before")
                axes[i][1].set_title(f"{col} - After")

            plt.tight_layout()
            plt.savefig(viz_dir / "distributions.png", dpi=120, bbox_inches="tight")
            plt.close()
        except Exception as e:
            logger.warning(f"Distribution plot failed: {e}")

    def _correlation_heatmap(self, df, viz_dir):
        """Correlation heatmap — uses Polars pearson_corr() matrix if available."""
        try:
            if self.use_polars:
                df_pl = pl.from_pandas(df)
                num_cols = [c for c in df_pl.columns if df_pl[c].dtype in POLARS_NUMERIC_TYPES]
                if len(num_cols) < 2:
                    return
                df_num = df_pl.select(num_cols).drop_nulls()
                # Build correlation matrix using Polars pearson_corr
                n = len(num_cols)
                corr_matrix = np.ones((n, n))
                for i, col_a in enumerate(num_cols):
                    for j, col_b in enumerate(num_cols):
                        if i == j:
                            continue
                        val = df_num.select(pl.corr(col_a, col_b)).item()
                        corr_matrix[i, j] = float(val) if val is not None else 0.0
                cols_for_plot = num_cols
            else:
                num_df = df.select_dtypes(include=np.number)
                if len(num_df.columns) < 2:
                    return
                corr = num_df.corr()
                corr_matrix = corr.values
                cols_for_plot = corr.columns.tolist()
                n = len(cols_for_plot)

            size = max(8, n * 0.7)
            fig, ax = plt.subplots(figsize=(size, size - 1))
            im = ax.imshow(corr_matrix, cmap="coolwarm", vmin=-1, vmax=1)
            plt.colorbar(im, ax=ax)
            ax.set_xticks(range(n))
            ax.set_yticks(range(n))
            ax.set_xticklabels(cols_for_plot, rotation=45, ha="right", fontsize=8)
            ax.set_yticklabels(cols_for_plot, fontsize=8)
            for i in range(n):
                for j in range(n):
                    ax.text(j, i, f"{corr_matrix[i, j]:.1f}",
                            ha="center", va="center", fontsize=6)
            ax.set_title("Correlation Heatmap - Cleaned Data", fontweight="bold")
            plt.tight_layout()
            plt.savefig(viz_dir / "correlation_heatmap.png", dpi=120, bbox_inches="tight")
            plt.close()
        except Exception as e:
            logger.warning(f"Correlation heatmap failed: {e}")
