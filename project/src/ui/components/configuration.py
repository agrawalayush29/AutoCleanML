"""configuration.py - User configuration collection UI"""
import streamlit as st


def render_configuration():
    st.markdown("<div class='section-head'>Pipeline Configuration</div>", unsafe_allow_html=True)
    st.markdown(
        "<div style='font-family:\"DM Mono\",monospace;font-size:0.75rem;color:#3d6080;margin-bottom:18px'>"
        "Customise the cleaning pipeline. Defaults work for most datasets.</div>",
        unsafe_allow_html=True,
    )

    config = st.session_state.config
    if not config:
        st.error("No config loaded. Please reload the app.")
        return

    # ── Domain Selection ──────────────────────────────────────────────────────
    with st.expander("🌐 Domain Selection", expanded=True):
        try:
            from src.intelligence.domain_rules_library import DomainRulesLibrary, DOMAIN_CATALOG
            _lib = DomainRulesLibrary()
            domain_options = {d["key"]: f"{d['icon']} {d['display_name']}" for d in _lib.get_available_domains()}
        except Exception:
            domain_options = {
                "generic":    "🌐 Generic / Universal",
                "bfsi":       "🏦 Banking, Financial Services & Insurance",
                "healthcare": "🏥 Healthcare & Clinical",
                "retail":     "🛒 Retail & E-commerce",
                "hr":         "👥 Human Resources",
                "telecom":    "📡 Telecommunications",
            }

        current_domain = st.session_state.get("domain", "generic")
        keys = list(domain_options.keys())
        current_idx = keys.index(current_domain) if current_domain in keys else 0

        selected_domain = st.selectbox(
            "Industry Domain",
            options=keys,
            index=current_idx,
            format_func=lambda k: domain_options.get(k, k),
            help="Select your industry to load domain-specific business rules automatically",
        )

        if selected_domain != st.session_state.get("domain"):
            try:
                from src.intelligence.domain_rules_library import DomainRulesLibrary
                _lib2 = DomainRulesLibrary()
                domain_rules = _lib2.load_domain_rules(selected_domain)
                custom_rules = st.session_state.get("custom_rules", [])
                st.session_state.domain = selected_domain
                st.session_state.active_rules = _lib2.merge_rules(domain_rules, custom_rules)
                st.success(f"Domain changed → {domain_options.get(selected_domain, selected_domain)} "
                           f"({len(domain_rules)} rules loaded)")
            except Exception as e:
                st.session_state.domain = selected_domain
                st.warning(f"Domain set but rules not loaded: {e}")

        _n = len(st.session_state.get("active_rules", []))
        _nc = len(st.session_state.get("custom_rules", []))
        st.markdown(
            f"<div style='font-family:\"DM Mono\",monospace;font-size:0.68rem;color:#3d6080;margin-top:6px'>"
            f"Active rules: <span style='color:#00d4ff'>{_n}</span> &nbsp;·&nbsp; "
            f"Custom overrides: <span style='color:#00d4ff'>{_nc}</span> &nbsp;·&nbsp; "
            f"Manage in <strong style='color:#00d4ff'>📋 Business Rules</strong></div>",
            unsafe_allow_html=True,
        )

    # ── Mode ──────────────────────────────────────────────────────────────────
    with st.expander("⚡ Processing Mode", expanded=True):
        mode = st.radio(
            "Speed vs Thoroughness",
            ["fast", "balanced", "thorough"],
            index=1,
            horizontal=True,
            help="fast: skip some stats tests | balanced: recommended | thorough: higher confidence threshold",
        )
        config.setdefault("mode", {})["name"] = mode
        mode_descs = {
            "fast":     "Skips heavy statistical tests; ideal for quick exploration or large files.",
            "balanced": "Recommended — full pipeline with default confidence thresholds.",
            "thorough": "Higher confidence required before auto-applying changes; slowest but most conservative.",
        }
        st.markdown(
            f"<div style='font-family:\"DM Mono\",monospace;font-size:0.72rem;color:#3d6080'>{mode_descs[mode]}</div>",
            unsafe_allow_html=True,
        )

    # ── Transformation Settings ───────────────────────────────────────────────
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

    # ── Feature Engineering ───────────────────────────────────────────────────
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

    # ── Intelligence Settings ─────────────────────────────────────────────────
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

    # ── Output Settings ───────────────────────────────────────────────────────
    with st.expander("📤 Output Settings", expanded=False):
        config.setdefault("output", {})["train_test_split"] = st.slider(
            "Train/test split ratio",
            0.5, 0.95, 0.80, 0.05
        )
        config["output"]["save_visualizations"] = st.checkbox("Generate visualizations", value=True)

    st.session_state.config = config

    if st.button("💾 Save Configuration", type="primary", use_container_width=True):
        st.success("✓ Configuration saved! Proceed to 🚀 Run Pipeline.")
