"""
diff_view.py - Side-by-Side Diff UI Component for AutoCleanML v3.

Shows Original Row vs Cleaned Row with:
  - Changed cells highlighted in red (original) / green (cleaned)
  - Summary of what changed and why
  - Column-level change statistics
  - Downloadable diff report
"""
import streamlit as st
import pandas as pd
import numpy as np
from typing import Optional


def render_diff_view(df_original: pd.DataFrame,
                     df_cleaned: pd.DataFrame,
                     operation_log: list):
    """
    Main entry point — renders the full diff view tab.
    """
    st.header("🔍 Side-by-Side Diff View")
    st.caption("Cells highlighted in 🔴 red were changed. 🟢 Green shows the new value.")

    if df_original is None or df_cleaned is None:
        st.warning("Run the pipeline first to see the diff.")
        return

    # ── Summary bar ────────────────────────────────────────────
    _render_change_summary(df_original, df_cleaned, operation_log)

    st.divider()

    # ── View mode selector ──────────────────────────────────────
    mode = st.radio(
        "View",
        ["Changed Rows Only", "All Rows", "Changed Columns Only"],
        horizontal=True
    )

    # ── Column filter ───────────────────────────────────────────
    common_cols = [c for c in df_original.columns if c in df_cleaned.columns]
    col_filter = st.multiselect(
        "Filter columns", options=common_cols, default=common_cols[:10]
    )
    if not col_filter:
        col_filter = common_cols

    st.divider()

    # ── Build and render diff table ─────────────────────────────
    _render_diff_table(df_original, df_cleaned, col_filter, mode)

    st.divider()

    # ── Per-column change stats ─────────────────────────────────
    with st.expander("📊 Per-Column Change Statistics"):
        _render_column_stats(df_original, df_cleaned, common_cols)

    # ── Lineage / Operation log ─────────────────────────────────
    with st.expander("📋 Operations That Caused Changes"):
        _render_op_log(operation_log)

    # ── Download diff ───────────────────────────────────────────
    _render_download(df_original, df_cleaned, common_cols)


def _render_change_summary(df_orig: pd.DataFrame, df_clean: pd.DataFrame,
                            op_log: list):
    """Top-level summary metrics."""
    orig_rows, orig_cols = df_orig.shape
    clean_rows, clean_cols = df_clean.shape

    rows_removed = orig_rows - clean_rows
    cols_added   = clean_cols - orig_cols
    n_ops        = len(op_log)

    # Count changed cells (on common rows/cols)
    changed_cells = _count_changed_cells(df_orig, df_clean)

    c1, c2, c3, c4, c5 = st.columns(5)
    c1.metric("Original Rows",  f"{orig_rows:,}")
    c2.metric("Cleaned Rows",   f"{clean_rows:,}", delta=f"-{rows_removed}" if rows_removed else None)
    c3.metric("Rows Removed",   f"{rows_removed:,}")
    c4.metric("Cells Changed",  f"{changed_cells:,}")
    c5.metric("Operations",     f"{n_ops}")


def _render_diff_table(df_orig: pd.DataFrame, df_clean: pd.DataFrame,
                        cols: list, mode: str):
    """Render the actual highlighted diff table."""

    # Align on index — use original index for matching
    orig_idx = set(df_orig.index)
    clean_idx = set(df_clean.index)

    removed_idx = orig_idx - clean_idx
    common_idx  = orig_idx & clean_idx

    # Filter cols to those in both
    cols = [c for c in cols if c in df_orig.columns and c in df_clean.columns]
    added_cols = [c for c in df_clean.columns if c not in df_orig.columns]

    if mode == "Changed Rows Only":
        # Find rows where any cell changed
        changed_idx = _find_changed_rows(df_orig, df_clean, cols, common_idx)
        show_idx = sorted(changed_idx)[:200]
    elif mode == "All Rows":
        show_idx = sorted(common_idx)[:200]
    else:  # Changed Columns Only
        changed_cols = _find_changed_cols(df_orig, df_clean, common_idx)
        cols = [c for c in cols if c in changed_cols]
        show_idx = sorted(common_idx)[:200]

    if not show_idx and not removed_idx:
        st.success("✅ No row-level changes detected in common rows.")
        return

    if show_idx:
        st.subheader(f"Changed Rows ({len(show_idx)} shown)")
        _render_styled_table(df_orig, df_clean, show_idx, cols)

    if removed_idx:
        st.subheader(f"🗑️ Removed Rows ({len(removed_idx)})")
        removed_df = df_orig.loc[sorted(removed_idx)[:50], cols]
        st.dataframe(
            removed_df.style.applymap(lambda _: "background-color: #ffcccc"),
            use_container_width=True
        )

    if added_cols:
        st.subheader(f"✨ New Columns Added ({len(added_cols)})")
        st.write(", ".join(f"`{c}`" for c in added_cols))


def _render_styled_table(df_orig: pd.DataFrame, df_clean: pd.DataFrame,
                          idx: list, cols: list):
    """
    Build a combined table with original and cleaned values side by side.
    Changed cells shown with color coding.
    """
    rows = []
    for i in idx:
        row = {"__row__": i}
        for col in cols:
            orig_val = df_orig.at[i, col] if col in df_orig.columns else None
            clean_val = df_clean.at[i, col] if col in df_clean.columns else None

            orig_str  = _fmt(orig_val)
            clean_str = _fmt(clean_val)
            changed   = not _vals_equal(orig_val, clean_val)

            if changed:
                row[f"{col} (before)"] = f"❌ {orig_str}"
                row[f"{col} (after)"]  = f"✅ {clean_str}"
            else:
                row[f"{col}"] = orig_str
        rows.append(row)

    if rows:
        display_df = pd.DataFrame(rows).set_index("__row__")
        # Color before/after columns
        def highlight_diff(val):
            if isinstance(val, str):
                if val.startswith("❌"):
                    return "background-color: #ffdddd; color: #cc0000"
                if val.startswith("✅"):
                    return "background-color: #ddffdd; color: #006600"
            return ""

        st.dataframe(
            display_df.style.applymap(highlight_diff),
            use_container_width=True,
            height=min(400, len(rows) * 38 + 60)
        )


def _render_column_stats(df_orig: pd.DataFrame, df_clean: pd.DataFrame,
                          cols: list):
    """Per-column change count table."""
    common_idx = list(set(df_orig.index) & set(df_clean.index))
    stats = []
    for col in cols:
        if col not in df_orig.columns or col not in df_clean.columns:
            continue
        n_changed = sum(
            not _vals_equal(df_orig.at[i, col], df_clean.at[i, col])
            for i in common_idx
        )
        pct = n_changed / len(common_idx) * 100 if common_idx else 0
        stats.append({
            "Column": col,
            "Changed Cells": n_changed,
            "% Changed": f"{pct:.1f}%",
            "Original Nulls": int(df_orig[col].isnull().sum()),
            "Cleaned Nulls":  int(df_clean[col].isnull().sum()),
        })

    stats.sort(key=lambda x: x["Changed Cells"], reverse=True)
    st.dataframe(pd.DataFrame(stats), use_container_width=True, hide_index=True)


def _render_op_log(op_log: list):
    """Render the operation log that caused the changes."""
    if not op_log:
        st.info("No operations logged.")
        return
    rows = []
    for i, op in enumerate(op_log, 1):
        rows.append({
            "#": i,
            "Operation": op.get("operation", ""),
            "Column": str(op.get("column", "")),
            "Action": op.get("action", ""),
            "Rows Affected": op.get("rows_affected", 0),
        })
    st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)


def _render_download(df_orig: pd.DataFrame, df_clean: pd.DataFrame, cols: list):
    """Download button for the diff report as CSV."""
    common_idx = sorted(set(df_orig.index) & set(df_clean.index))
    rows = []
    for i in common_idx:
        for col in cols:
            if col not in df_orig.columns or col not in df_clean.columns:
                continue
            orig_val  = df_orig.at[i, col]
            clean_val = df_clean.at[i, col]
            if not _vals_equal(orig_val, clean_val):
                rows.append({
                    "row_index": i,
                    "column": col,
                    "original_value": _fmt(orig_val),
                    "cleaned_value":  _fmt(clean_val),
                })

    if rows:
        diff_df = pd.DataFrame(rows)
        csv = diff_df.to_csv(index=False).encode()
        st.download_button(
            "⬇️ Download Diff Report (CSV)",
            csv, "diff_report.csv", "text/csv"
        )


# ── Helpers ───────────────────────────────────────────────────────

def _fmt(val) -> str:
    if val is None or (isinstance(val, float) and np.isnan(val)):
        return "NULL"
    return str(val)


def _vals_equal(a, b) -> bool:
    try:
        if pd.isna(a) and pd.isna(b):
            return True
        if pd.isna(a) or pd.isna(b):
            return False
        return a == b
    except Exception:
        return str(a) == str(b)


def _count_changed_cells(df_orig: pd.DataFrame, df_clean: pd.DataFrame) -> int:
    common_idx  = list(set(df_orig.index) & set(df_clean.index))
    common_cols = [c for c in df_orig.columns if c in df_clean.columns]
    count = 0
    for i in common_idx:
        for col in common_cols:
            if not _vals_equal(df_orig.at[i, col], df_clean.at[i, col]):
                count += 1
    return count


def _find_changed_rows(df_orig, df_clean, cols, common_idx) -> set:
    changed = set()
    for i in common_idx:
        for col in cols:
            if not _vals_equal(df_orig.at[i, col], df_clean.at[i, col]):
                changed.add(i)
                break
    return changed


def _find_changed_cols(df_orig, df_clean, common_idx) -> set:
    common_cols = [c for c in df_orig.columns if c in df_clean.columns]
    changed = set()
    for col in common_cols:
        for i in list(common_idx)[:500]:  # Sample for speed
            if not _vals_equal(df_orig.at[i, col], df_clean.at[i, col]):
                changed.add(col)
                break
    return changed
