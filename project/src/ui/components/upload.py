"""
upload.py  —  AutoCleanML v4  (lazy-safe UI component)

Saves the uploaded file to a temp path and stores the path in session state.
Previews come from a 500-row sample only — the full file is never loaded.
"""
import os
import tempfile

import pandas as pd
import streamlit as st


PREVIEW_ROWS = 500   # rows shown in UI; never the full file


def render_upload():
    st.header("📤 Upload Dataset")
    st.markdown("Upload a CSV file to begin cleaning.")

    uploaded = st.file_uploader(
        "Drop your CSV here",
        type=["csv"],
        help="Supports UTF-8, latin-1 encoded CSV files",
    )

    if uploaded:
        try:
            # ── Save to disk so the pipeline can scan it lazily ──────────
            tmp = tempfile.NamedTemporaryFile(
                suffix=".csv", delete=False, mode="wb"
            )
            tmp.write(uploaded.read())
            tmp.flush()
            tmp_path = tmp.name
            tmp.close()

            st.session_state.uploaded_path = tmp_path
            st.session_state.uploaded_name = uploaded.name

            # ── Preview sample only — never load the full file ────────────
            sample = pd.read_csv(tmp_path, nrows=PREVIEW_ROWS, low_memory=False)

            # Estimate total rows from file size + bytes-per-row in sample
            try:
                file_bytes = os.path.getsize(tmp_path)
                sample_bytes = 0
                with open(tmp_path, encoding="utf-8", errors="ignore") as f:
                    for i, line in enumerate(f):
                        if i == 0:
                            continue
                        sample_bytes += len(line.encode("utf-8"))
                        if i > 200:
                            break
                avg_row = sample_bytes / 200 if sample_bytes else 100
                est_rows = int(file_bytes / max(avg_row, 1))
            except Exception:
                est_rows = "?"

            file_mb = os.path.getsize(tmp_path) / (1024 * 1024)

            st.success(
                f"✅ Received **{uploaded.name}** "
                f"({file_mb:.1f} MB, ~{est_rows:,} rows × {sample.shape[1]} cols)"
            )

            col1, col2, col3, col4 = st.columns(4)
            col1.metric("Est. Rows", f"~{est_rows:,}" if isinstance(est_rows, int) else est_rows)
            col2.metric("Columns", sample.shape[1])
            col3.metric("File Size", f"{file_mb:.1f} MB")
            null_pct = sample.isnull().mean().mean() * 100
            col4.metric("Avg Missing (sample)", f"{null_pct:.1f}%")

            st.subheader(f"Preview (first {len(sample):,} rows)")
            st.dataframe(sample, use_container_width=True)

            st.subheader("Missing Values (sample)")
            null_df = (
                sample.isnull().sum()
                .reset_index()
                .rename(columns={"index": "Column", 0: "Missing Count"})
            )
            null_df["Missing %"] = (
                null_df["Missing Count"] / max(len(sample), 1) * 100
            ).round(1)
            null_df = null_df[null_df["Missing Count"] > 0].sort_values(
                "Missing %", ascending=False
            )
            if len(null_df) > 0:
                st.dataframe(null_df, use_container_width=True)
            else:
                st.success("No missing values in sample!")

        except Exception as exc:
            st.error(f"Could not process file: {exc}")
    else:
        st.info("Waiting for file upload...")
        st.markdown("**Sample datasets to try:** Titanic, Iris, Housing prices, Customer churn")
