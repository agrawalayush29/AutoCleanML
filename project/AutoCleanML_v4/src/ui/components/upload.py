"""upload.py - File upload UI component"""
import streamlit as st
import pandas as pd


def render_upload():
    st.header("📤 Upload Dataset")
    st.markdown("Upload a CSV file to begin cleaning.")

    uploaded = st.file_uploader(
        "Drop your CSV here",
        type=["csv"],
        help="Supports UTF-8, latin-1 encoded CSV files"
    )

    if uploaded:
        try:
            df = pd.read_csv(uploaded, low_memory=False)
            st.session_state.df_raw = df
            st.success(f"✅ Loaded: **{df.shape[0]:,} rows × {df.shape[1]} columns**")

            st.subheader("Quick Preview")
            st.dataframe(df.head(10), use_container_width=True)

            col1, col2, col3 = st.columns(3)
            with col1:
                st.metric("Rows", f"{df.shape[0]:,}")
            with col2:
                st.metric("Columns", df.shape[1])
            with col3:
                null_pct = df.isnull().mean().mean() * 100
                st.metric("Avg Missing %", f"{null_pct:.1f}%")

            # Null summary
            st.subheader("Missing Values Summary")
            null_df = (df.isnull().sum()
                       .reset_index()
                       .rename(columns={"index": "Column", 0: "Missing Count"}))
            null_df["Missing %"] = (null_df["Missing Count"] / len(df) * 100).round(1)
            null_df = null_df[null_df["Missing Count"] > 0].sort_values("Missing %", ascending=False)
            if len(null_df) > 0:
                st.dataframe(null_df, use_container_width=True)
            else:
                st.success("No missing values found!")

        except Exception as e:
            st.error(f"Could not parse CSV: {e}")
    else:
        st.info("Waiting for file upload...")
        # Example datasets hint
        st.markdown("**Sample datasets to try:**")
        st.markdown("- Titanic, Iris, Housing prices, Customer churn")
