"""preview.py - Data preview component"""
import streamlit as st
import pandas as pd


def render_preview():
    st.header("👁️  Data Preview")
    df = st.session_state.get("df_raw")
    if df is None:
        st.warning("Upload a dataset first.")
        return

    tab1, tab2, tab3 = st.tabs(["📋 Sample Rows", "📊 Statistics", "🔍 Column Info"])

    with tab1:
        n = st.slider("Rows to show", 5, 100, 20)
        st.dataframe(df.head(n), use_container_width=True)

    with tab2:
        st.dataframe(df.describe(include="all").T, use_container_width=True)

    with tab3:
        col_info = pd.DataFrame({
            "dtype": df.dtypes.astype(str),
            "null_count": df.isnull().sum(),
            "null_%": (df.isnull().mean() * 100).round(1),
            "unique": df.nunique(),
            "unique_%": (df.nunique() / len(df) * 100).round(1),
            "sample": [df[c].dropna().iloc[0] if df[c].notna().any() else "N/A" for c in df.columns]
        })
        st.dataframe(col_info, use_container_width=True)
