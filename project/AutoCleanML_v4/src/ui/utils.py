"""
utils.py - UI utility functions for AutoCleanML Streamlit app
Shared helpers used across all UI components.
"""
import streamlit as st
import pandas as pd
import numpy as np
from pathlib import Path


# ─────────────────────────────────────────────────────────────
# FORMATTING HELPERS
# ─────────────────────────────────────────────────────────────

def format_number(n: float, decimals: int = 1) -> str:
    """Format large numbers with commas"""
    if isinstance(n, int):
        return f"{n:,}"
    return f"{n:,.{decimals}f}"


def format_pct(value: float, decimals: int = 1) -> str:
    """Format as percentage string"""
    return f"{value:.{decimals}f}%"


def quality_color(score: float) -> str:
    """Returns color string based on quality score"""
    if score >= 80:
        return "green"
    elif score >= 60:
        return "orange"
    else:
        return "red"


def quality_emoji(score: float) -> str:
    """Returns emoji based on quality score"""
    if score >= 80:
        return "✅"
    elif score >= 60:
        return "⚠️"
    else:
        return "❌"


def sem_type_badge(sem_type: str) -> str:
    """Returns an emoji badge for a semantic type"""
    badges = {
        "age":          "🔢",
        "salary":       "💰",
        "price":        "💰",
        "email":        "📧",
        "phone":        "📞",
        "date":         "📅",
        "date_iso":     "📅",
        "datetime":     "📅",
        "boolean":      "✔️",
        "category":     "🏷️",
        "gender":       "👤",
        "id":           "🔑",
        "name":         "🪪",
        "address":      "📍",
        "latitude":     "🗺️",
        "longitude":    "🗺️",
        "score":        "⭐",
        "percentage":   "📊",
        "probability":  "🎲",
        "url":          "🔗",
        "description":  "📝",
        "text":         "📝",
        "numeric":      "🔢",
        "unknown":      "❓",
        "empty":        "⬜",
    }
    return badges.get(sem_type, "❓")


# ─────────────────────────────────────────────────────────────
# DATAFRAME DISPLAY HELPERS
# ─────────────────────────────────────────────────────────────

def render_metric_row(metrics: dict):
    """Renders a row of st.metric boxes from a dict"""
    cols = st.columns(len(metrics))
    for i, (label, value) in enumerate(metrics.items()):
        with cols[i]:
            if isinstance(value, tuple):  # (value, delta)
                st.metric(label, value[0], delta=value[1])
            else:
                st.metric(label, value)


def render_quality_bar(score: float, label: str = "Quality Score"):
    """Renders a colored progress bar for quality score"""
    color = quality_color(score)
    emoji = quality_emoji(score)
    st.markdown(
        f"**{emoji} {label}: {score:.1f}/100**"
    )
    st.progress(int(score) / 100)


def render_null_heatmap(df: pd.DataFrame):
    """Renders a simple text-based null heatmap"""
    null_pcts = df.isnull().mean() * 100
    null_df = pd.DataFrame({
        "Column": null_pcts.index,
        "Missing %": null_pcts.values.round(1),
        "Status": null_pcts.apply(
            lambda x: "🔴 High" if x > 60 else ("🟡 Medium" if x > 10 else "🟢 Good")
        )
    }).sort_values("Missing %", ascending=False)
    st.dataframe(null_df, use_container_width=True, hide_index=True)


def render_operation_table(operation_log: list):
    """Renders a clean operation log table"""
    if not operation_log:
        st.info("No operations logged yet.")
        return
    rows = []
    for i, op in enumerate(operation_log, 1):
        rows.append({
            "#": i,
            "Operation": op.get("operation", ""),
            "Column": str(op.get("column", "")),
            "Action": op.get("action", ""),
            "Method": op.get("method", "-"),
            "Rows Affected": op.get("rows_affected", 0),
        })
    df = pd.DataFrame(rows)
    st.dataframe(df, use_container_width=True, hide_index=True)


def render_column_meta_table(column_meta: dict):
    """Renders semantic metadata for all columns"""
    if not column_meta:
        st.info("No column metadata available.")
        return
    rows = []
    for col, meta in column_meta.items():
        sem = meta.get("semantic_type", "unknown")
        rows.append({
            "Column": col,
            "Type": f"{sem_type_badge(sem)} {sem}",
            "Numeric": "✓" if meta.get("is_numeric") else "",
            "Categorical": "✓" if meta.get("is_categorical") else "",
            "DateTime": "✓" if meta.get("is_datetime") else "",
            "ID": "✓" if meta.get("is_id") else "",
            "Null %": format_pct(meta.get("null_pct", 0)),
            "Unique": format_number(meta.get("unique_count", 0)),
            "Bounds": str(meta.get("domain_bounds", "-")),
        })
    st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)


# ─────────────────────────────────────────────────────────────
# SESSION STATE HELPERS
# ─────────────────────────────────────────────────────────────

def check_data_uploaded() -> bool:
    """Returns True if data has been uploaded, shows warning otherwise"""
    if st.session_state.get("df_raw") is None:
        st.warning("⬆️ Please upload a dataset first (go to **📤 Upload Dataset**).")
        return False
    return True


def check_pipeline_run() -> bool:
    """Returns True if pipeline has been run"""
    if not st.session_state.get("run_complete"):
        st.warning("▶️ Please run the cleaning pipeline first (go to **🚀 Run Cleaning**).")
        return False
    return True


def get_output_path(relative: str) -> Path:
    """Returns absolute path to an output file"""
    ROOT = Path(__file__).parent.parent.parent
    return ROOT / "outputs" / relative


# ─────────────────────────────────────────────────────────────
# DOWNLOAD HELPERS
# ─────────────────────────────────────────────────────────────

def download_button_csv(df: pd.DataFrame, filename: str, label: str = "⬇️ Download CSV"):
    """Renders a Streamlit download button for a DataFrame as CSV"""
    csv_bytes = df.to_csv(index=False).encode("utf-8")
    st.download_button(label, csv_bytes, filename, "text/csv")


def download_button_file(path: Path, label: str, mime: str = "text/plain"):
    """Renders a Streamlit download button for any file"""
    if path.exists():
        st.download_button(label, path.read_bytes(), path.name, mime)
    else:
        st.caption(f"_{path.name} not yet generated_")


# ─────────────────────────────────────────────────────────────
# SIDEBAR INFO
# ─────────────────────────────────────────────────────────────

def render_sidebar_status():
    """Renders pipeline status indicators in sidebar"""
    with st.sidebar:
        st.divider()
        st.caption("**Pipeline Status**")

        df = st.session_state.get("df_raw")
        st.write("📤 Data Uploaded:", "✅" if df is not None else "⬜")
        if df is not None:
            st.caption(f"   {df.shape[0]:,} rows × {df.shape[1]} cols")

        run = st.session_state.get("run_complete", False)
        st.write("🚀 Cleaning Run:", "✅" if run else "⬜")
        if run:
            score = st.session_state.get("quality_report", {}).get("quality", {}).get("overall_score", 0)
            st.caption(f"   Quality: {score:.1f}/100")

        kb_path = Path(__file__).parent.parent.parent / "data" / "knowledge_base" / "knowledge_base.json"
        st.write("🧠 Knowledge Base:", "✅" if kb_path.exists() else "⬜ (builds after feedback)")
