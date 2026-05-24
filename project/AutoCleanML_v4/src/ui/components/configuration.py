"""configuration.py - User configuration collection UI"""
import streamlit as st


def render_configuration():
    st.header("⚙️  Configuration")
    st.markdown("Customize the cleaning pipeline. Defaults work for most datasets.")

    config = st.session_state.config

    with st.expander("🔧 Transformation Settings", expanded=True):
        col1, col2 = st.columns(2)
        with col1:
            col_thresh = st.slider(
                "Drop column if missing > X%",
                min_value=10, max_value=100, step=5,
                value=int(config.get("transformation", {}).get("missing_col_threshold", 0.60) * 100)
            )
            config.setdefault("transformation", {})["missing_col_threshold"] = col_thresh / 100

            outlier_mult = st.slider(
                "IQR outlier multiplier",
                min_value=1.5, max_value=5.0, step=0.5,
                value=float(config.get("transformation", {}).get("outlier_iqr_multiplier", 3.0))
            )
            config["transformation"]["outlier_iqr_multiplier"] = outlier_mult

        with col2:
            row_thresh = st.slider(
                "Drop row if missing > X%",
                min_value=10, max_value=100, step=5,
                value=int(config.get("transformation", {}).get("missing_row_threshold", 0.70) * 100)
            )
            config["transformation"]["missing_row_threshold"] = row_thresh / 100

            outlier_strat = st.selectbox(
                "Outlier strategy",
                ["cap", "remove", "flag"],
                index=["cap", "remove", "flag"].index(
                    config.get("transformation", {}).get("outlier_strategy", "cap")
                )
            )
            config["transformation"]["outlier_strategy"] = outlier_strat

    with st.expander("🔬 Feature Engineering", expanded=False):
        col1, col2 = st.columns(2)
        with col1:
            config.setdefault("feature_engineering", {})["create_date_features"] = st.checkbox(
                "Extract date features (year, month, etc.)", value=True
            )
            config["feature_engineering"]["encode_categoricals"] = st.checkbox(
                "Encode categorical columns", value=True
            )
        with col2:
            config["feature_engineering"]["create_aggregate_features"] = st.checkbox(
                "Create aggregate numeric features", value=True
            )

    with st.expander("🤖 Intelligence Settings", expanded=False):
        config.setdefault("intelligence", {})["use_llm"] = st.checkbox(
            "Enable LLM enhancement (requires Ollama installed)", value=False
        )
        config["intelligence"]["llm_model"] = st.text_input(
            "Ollama model name", value="llama3.2"
        )
        config["intelligence"]["confidence_threshold"] = st.slider(
            "Confidence threshold for auto-apply",
            0.0, 1.0, 0.70, 0.05
        )

    with st.expander("📤 Output Settings", expanded=False):
        config.setdefault("output", {})["train_test_split"] = st.slider(
            "Train/test split ratio",
            0.5, 0.95, 0.80, 0.05
        )
        config["output"]["save_visualizations"] = st.checkbox("Generate visualizations", value=True)

    st.session_state.config = config

    if st.button("💾 Save Configuration", type="primary"):
        st.success("Configuration saved! Proceed to Run Cleaning.")
