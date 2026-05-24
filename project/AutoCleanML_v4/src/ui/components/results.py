"""results.py - Results display and download component"""
import streamlit as st
import pandas as pd
from pathlib import Path


def render_results():
    st.header("📊 Results")

    if not st.session_state.get("run_complete"):
        st.warning("Run the cleaning pipeline first.")
        return

    df_raw = st.session_state.df_raw
    df_clean = st.session_state.df_cleaned
    quality = st.session_state.quality_report.get("quality", {})
    ops = st.session_state.operation_log

    # ── Quality Score Dashboard ──────────────────────────────────
    st.subheader("Data Quality Score")
    overall = quality.get("overall_score", 0)
    col_score, col_dims = st.columns([1, 3])
    with col_score:
        color = "green" if overall >= 80 else "orange" if overall >= 60 else "red"
        st.metric("Overall Score", f"{overall:.1f}/100")
    with col_dims:
        dims = quality.get("dimensions", {})
        cols = st.columns(len(dims))
        for i, (dim, score) in enumerate(dims.items()):
            with cols[i]:
                st.metric(dim, f"{score:.0f}")

    # ── Shape Comparison ─────────────────────────────────────────
    st.subheader("Dataset Size")
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Rows Before", f"{len(df_raw):,}")
    c2.metric("Rows After", f"{len(df_clean):,}", delta=f"-{len(df_raw)-len(df_clean)}")
    c3.metric("Cols Before", df_raw.shape[1])
    c4.metric("Cols After", df_clean.shape[1], delta=df_clean.shape[1]-df_raw.shape[1])

    # ── Cleaned Data Preview ─────────────────────────────────────
    st.subheader("Cleaned Dataset Preview")
    st.dataframe(df_clean.head(20), use_container_width=True)

    # ── Operations Log ───────────────────────────────────────────
    st.subheader(f"Operations Performed ({len(ops)})")
    ops_df = pd.DataFrame(ops)[["operation", "column", "action", "method", "rows_affected"]]
    st.dataframe(ops_df, use_container_width=True)

    # ── Column Semantic Analysis ─────────────────────────────────
    st.subheader("Column Semantic Analysis")
    meta = st.session_state.column_meta
    if meta:
        meta_rows = []
        for col, m in meta.items():
            meta_rows.append({
                "Column": col,
                "Semantic Type": m.get("semantic_type", "?"),
                "Is Numeric": "✓" if m.get("is_numeric") else "",
                "Is Categorical": "✓" if m.get("is_categorical") else "",
                "Is DateTime": "✓" if m.get("is_datetime") else "",
                "Is ID": "✓" if m.get("is_id") else "",
                "Domain Bounds": str(m.get("domain_bounds", "-")),
                "Null%": f"{m.get('null_pct',0):.1f}%",
            })
        st.dataframe(pd.DataFrame(meta_rows), use_container_width=True)

    # ── Visualizations ────────────────────────────────────────────
    ROOT = Path(__file__).parent.parent.parent.parent
    OUT  = ROOT / "outputs"
    viz_dir = OUT / "visualizations"
    if viz_dir.exists():
        st.subheader("Visualizations")
        imgs = list(viz_dir.glob("*.png"))
        if imgs:
            cols = st.columns(min(2, len(imgs)))
            for i, img in enumerate(imgs):
                with cols[i % 2]:
                    st.image(str(img), caption=img.stem.replace("_", " ").title(), use_column_width=True)

    # ── Downloads ────────────────────────────────────────────────
    st.subheader("Download Outputs")
    col_dl1, col_dl2, col_dl3 = st.columns(3)
    with col_dl1:
        csv_bytes = df_clean.to_csv(index=False).encode()
        st.download_button("⬇️ Cleaned CSV", csv_bytes, "cleaned_data.csv", "text/csv")
    with col_dl2:
        report_path = OUT / "reports" / "operations_log.txt"
        if report_path.exists():
            st.download_button("⬇️ Operations Report", report_path.read_bytes(),
                               "operations_log.txt", "text/plain")
    with col_dl3:
        pipeline_path = OUT / "pipelines" / "pipeline.json"
        if pipeline_path.exists():
            st.download_button("⬇️ Pipeline JSON", pipeline_path.read_bytes(),
                               "pipeline.json", "application/json")
