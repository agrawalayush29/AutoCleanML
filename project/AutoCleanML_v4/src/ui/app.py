"""
app.py - AutoCleanML v3 — Redesigned UI
Run: streamlit run src/ui/app.py
"""
import sys
from pathlib import Path
ROOT = Path(__file__).parent.parent.parent
sys.path.insert(0, str(ROOT))

import streamlit as st
import pandas as pd
import yaml

st.set_page_config(
    page_title="AutoCleanML",
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── GLOBAL CSS ─────────────────────────────────────────────────────────────────
st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Syne:wght@400;600;700;800&family=DM+Mono:wght@300;400;500&family=DM+Sans:ital,wght@0,300;0,400;0,500;1,300&display=swap');

/* ── Base ── */
html, body, [class*="css"] {
    font-family: 'DM Sans', sans-serif;
}
.stApp {
    background: #080c14;
}

/* ── Sidebar ── */
[data-testid="stSidebar"] {
    background: #0d1220 !important;
    border-right: 1px solid #1a2540;
}
[data-testid="stSidebar"] * {
    color: #c8d6f0 !important;
}

/* ── Hide default header & footer ── */
#MainMenu, footer, header { visibility: hidden; }

/* ── Custom scrollbar ── */
::-webkit-scrollbar { width: 4px; height: 4px; }
::-webkit-scrollbar-track { background: #0d1220; }
::-webkit-scrollbar-thumb { background: #1e3a5f; border-radius: 2px; }

/* ── Metric cards ── */
[data-testid="metric-container"] {
    background: #0d1828;
    border: 1px solid #1a2e4a;
    border-radius: 12px;
    padding: 16px 20px !important;
    transition: border-color 0.2s;
}
[data-testid="metric-container"]:hover {
    border-color: #00d4ff44;
}
[data-testid="stMetricLabel"] {
    color: #6888aa !important;
    font-family: 'DM Mono', monospace !important;
    font-size: 0.7rem !important;
    letter-spacing: 0.08em !important;
    text-transform: uppercase !important;
}
[data-testid="stMetricValue"] {
    color: #e8f4ff !important;
    font-family: 'Syne', sans-serif !important;
    font-size: 1.6rem !important;
    font-weight: 700 !important;
}
[data-testid="stMetricDelta"] {
    font-family: 'DM Mono', monospace !important;
    font-size: 0.75rem !important;
}

/* ── Dataframe ── */
[data-testid="stDataFrame"] {
    border: 1px solid #1a2e4a !important;
    border-radius: 10px !important;
    overflow: hidden;
}
.dvn-scroller { background: #0a111e !important; }

/* ── Buttons ── */
.stButton > button {
    background: linear-gradient(135deg, #0062ff, #00d4ff) !important;
    color: #fff !important;
    border: none !important;
    border-radius: 8px !important;
    font-family: 'Syne', sans-serif !important;
    font-weight: 600 !important;
    font-size: 0.9rem !important;
    letter-spacing: 0.03em !important;
    padding: 10px 24px !important;
    transition: all 0.25s !important;
    box-shadow: 0 0 20px #0062ff30 !important;
}
.stButton > button:hover {
    transform: translateY(-2px) !important;
    box-shadow: 0 0 32px #00d4ff50 !important;
}

/* ── Select / Text inputs ── */
.stSelectbox > div > div, .stTextInput > div > div {
    background: #0d1828 !important;
    border-color: #1a2e4a !important;
    color: #c8d6f0 !important;
    border-radius: 8px !important;
}

/* ── File uploader ── */
[data-testid="stFileUploader"] {
    background: #0d1828;
    border: 2px dashed #1a2e4a;
    border-radius: 16px;
    padding: 24px;
    transition: border-color 0.3s;
}
[data-testid="stFileUploader"]:hover { border-color: #00d4ff66; }

/* ── Expander ── */
[data-testid="stExpander"] {
    background: #0d1828 !important;
    border: 1px solid #1a2e4a !important;
    border-radius: 10px !important;
}

/* ── Tabs ── */
[data-testid="stTabs"] [data-baseweb="tab"] {
    font-family: 'DM Mono', monospace !important;
    font-size: 0.78rem !important;
    color: #6888aa !important;
    letter-spacing: 0.05em !important;
}
[data-testid="stTabs"] [aria-selected="true"] {
    color: #00d4ff !important;
    border-bottom-color: #00d4ff !important;
}

/* ── Alerts ── */
.stSuccess { background: #0a2e1a !important; border-color: #00ff8840 !important; color: #5fff9a !important; border-radius: 10px !important; }
.stWarning { background: #2a1e0a !important; border-color: #ffa50040 !important; color: #ffcc70 !important; border-radius: 10px !important; }
.stError   { background: #2a0a0a !important; border-color: #ff404040 !important; color: #ff8080 !important; border-radius: 10px !important; }
.stInfo    { background: #0a1e2e !important; border-color: #00d4ff30 !important; color: #80d4ff !important; border-radius: 10px !important; }

/* ── Spinner ── */
.stSpinner > div { border-top-color: #00d4ff !important; }

/* ── Progress bar ── */
.stProgress > div > div { background: linear-gradient(90deg, #0062ff, #00d4ff) !important; }

/* ── Checkbox ── */
[data-testid="stCheckbox"] label { color: #8aafcc !important; font-size: 0.88rem !important; }

/* ── Radio in sidebar ── */
[data-testid="stSidebar"] .stRadio label { font-size: 0.85rem !important; font-family: 'DM Mono', monospace !important; }
[data-testid="stSidebar"] .stRadio [aria-checked="true"] + div { color: #00d4ff !important; }

/* ── Divider ── */
hr { border-color: #1a2540 !important; }

/* ── Custom classes ── */
.page-title {
    font-family: 'Syne', sans-serif;
    font-size: 2rem;
    font-weight: 800;
    color: #e8f4ff;
    letter-spacing: -0.02em;
    margin-bottom: 4px;
}
.page-sub {
    font-family: 'DM Mono', monospace;
    font-size: 0.78rem;
    color: #3d6080;
    letter-spacing: 0.06em;
    text-transform: uppercase;
    margin-bottom: 28px;
}
.accent { color: #00d4ff; }
.tag {
    display: inline-block;
    background: #0a1e30;
    border: 1px solid #1a3a55;
    color: #5aafcc;
    font-family: 'DM Mono', monospace;
    font-size: 0.7rem;
    padding: 2px 10px;
    border-radius: 20px;
    margin: 2px;
    letter-spacing: 0.04em;
}
.stat-card {
    background: linear-gradient(135deg, #0d1828, #0a1422);
    border: 1px solid #1a2e4a;
    border-radius: 14px;
    padding: 20px 24px;
    margin-bottom: 12px;
}
.stat-label {
    font-family: 'DM Mono', monospace;
    font-size: 0.68rem;
    color: #3d6080;
    text-transform: uppercase;
    letter-spacing: 0.1em;
}
.stat-val {
    font-family: 'Syne', sans-serif;
    font-size: 1.8rem;
    font-weight: 800;
    color: #e8f4ff;
}
.op-row {
    background: #0d1828;
    border-left: 3px solid #1a3a55;
    border-radius: 0 8px 8px 0;
    padding: 10px 16px;
    margin-bottom: 6px;
    font-size: 0.84rem;
    color: #a0bcd8;
}
.op-row .op-name {
    font-family: 'DM Mono', monospace;
    font-size: 0.75rem;
    color: #00d4ff;
    font-weight: 500;
}
.op-row.important { border-left-color: #0062ff; }
.score-ring {
    text-align: center;
    padding: 16px;
}
.dim-bar {
    background: #0a111e;
    border: 1px solid #1a2e4a;
    border-radius: 8px;
    padding: 12px 16px;
    margin-bottom: 8px;
}
.dim-fill {
    height: 4px;
    border-radius: 2px;
    background: linear-gradient(90deg, #0062ff, #00d4ff);
    margin-top: 6px;
    transition: width 0.8s ease;
}
.logo-area {
    padding: 20px 16px 12px;
    border-bottom: 1px solid #1a2540;
    margin-bottom: 16px;
}
.logo-title {
    font-family: 'Syne', sans-serif;
    font-size: 1.2rem;
    font-weight: 800;
    color: #e8f4ff;
    letter-spacing: -0.01em;
}
.logo-sub {
    font-family: 'DM Mono', monospace;
    font-size: 0.65rem;
    color: #3d6080;
    letter-spacing: 0.08em;
    text-transform: uppercase;
}
.status-dot {
    display: inline-block;
    width: 7px;
    height: 7px;
    border-radius: 50%;
    margin-right: 6px;
}
.dot-green { background: #00ff88; box-shadow: 0 0 6px #00ff88; }
.dot-grey  { background: #2a3a50; }
.hero-glow {
    background: radial-gradient(ellipse at 50% 0%, #0062ff14 0%, transparent 70%);
    padding: 40px 0 20px;
    text-align: center;
}
.hero-title {
    font-family: 'Syne', sans-serif;
    font-size: 3.2rem;
    font-weight: 800;
    color: #e8f4ff;
    letter-spacing: -0.04em;
    line-height: 1.1;
}
.hero-accent {
    background: linear-gradient(135deg, #0062ff, #00d4ff);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
    background-clip: text;
}
.hero-sub {
    font-family: 'DM Sans', sans-serif;
    font-size: 1rem;
    color: #3d6080;
    margin-top: 8px;
    font-weight: 300;
}
.feature-chip {
    display: inline-block;
    background: #0d1828;
    border: 1px solid #1a2e4a;
    color: #5aafcc;
    font-family: 'DM Mono', monospace;
    font-size: 0.72rem;
    padding: 5px 14px;
    border-radius: 20px;
    margin: 3px;
}
.upload-zone {
    border: 2px dashed #1a3a55;
    border-radius: 20px;
    padding: 48px;
    text-align: center;
    background: linear-gradient(135deg, #0d1828, #080c14);
    transition: all 0.3s;
}
.upload-icon {
    font-size: 3rem;
    margin-bottom: 12px;
}
.upload-title {
    font-family: 'Syne', sans-serif;
    font-size: 1.2rem;
    font-weight: 700;
    color: #c8d6f0;
}
.upload-hint {
    font-family: 'DM Mono', monospace;
    font-size: 0.72rem;
    color: #3d6080;
    margin-top: 6px;
}
.col-pill {
    display: inline-block;
    background: #0a1828;
    border: 1px solid #1a3050;
    color: #7aafd8;
    font-family: 'DM Mono', monospace;
    font-size: 0.68rem;
    padding: 3px 10px;
    border-radius: 5px;
    margin: 2px;
}
.section-head {
    font-family: 'Syne', sans-serif;
    font-size: 1rem;
    font-weight: 700;
    color: #c8d6f0;
    margin-bottom: 14px;
    padding-bottom: 8px;
    border-bottom: 1px solid #1a2540;
}
.run-config-card {
    background: #0d1828;
    border: 1px solid #1a2e4a;
    border-radius: 14px;
    padding: 24px;
    margin-bottom: 16px;
}
</style>
""", unsafe_allow_html=True)

# ── Session state defaults ─────────────────────────────────────────────────────
DEFAULTS = {
    "df_raw": None, "df_cleaned": None, "df_original_copy": None,
    "run_complete": False, "operation_log": [], "quality_report": {},
    "column_meta": {}, "config": None, "target_col": None,
    "lineage": None, "causal_result": None, "anomaly_explanations": [],
    "undo_manager": None,
}
for k, v in DEFAULTS.items():
    if k not in st.session_state:
        st.session_state[k] = v


def load_config():
    if st.session_state.config:
        return st.session_state.config
    with open(ROOT / "config" / "default_config.yaml") as f:
        cfg = yaml.safe_load(f)
    st.session_state.config = cfg
    return cfg


# ── SIDEBAR ───────────────────────────────────────────────────────────────────
with st.sidebar:
    st.markdown("""
    <div class="logo-area">
        <div class="logo-title">⚡ AutoClean<span style="color:#00d4ff">ML</span></div>
        <div class="logo-sub">Intelligent Data Cleaning · v4</div>
    </div>
    """, unsafe_allow_html=True)

    page = st.radio("", [
        "🏠  Home",
        "📂  Upload Data",
        "⚙️  Configure",
        "👁️  Preview",
        "🚀  Run Pipeline",
        "📊  Results",
        "🔍  Diff View",
        "🗺️  Lineage",
        "🔗  Causal",
        "💬  Feedback",
    ], label_visibility="collapsed")

    st.markdown("<div style='margin-top:20px'>", unsafe_allow_html=True)
    st.markdown("<div class='section-head' style='font-size:0.7rem;letter-spacing:0.1em;text-transform:uppercase;color:#3d6080'>Pipeline Status</div>", unsafe_allow_html=True)

    df_check = st.session_state.df_raw
    dot_data = "dot-green" if df_check is not None else "dot-grey"
    label_data = f"{df_check.shape[0]:,} rows × {df_check.shape[1]} cols" if df_check is not None else "No data loaded"
    st.markdown(f"<div style='font-size:0.8rem;margin-bottom:6px;color:#8aafcc'><span class='status-dot {dot_data}'></span>Data Upload</div>", unsafe_allow_html=True)
    st.markdown(f"<div style='font-family:DM Mono,monospace;font-size:0.68rem;color:#3d6080;margin-left:14px;margin-bottom:12px'>{label_data}</div>", unsafe_allow_html=True)

    run_check = st.session_state.run_complete
    dot_run = "dot-green" if run_check else "dot-grey"
    if run_check:
        score = st.session_state.quality_report.get("quality", {}).get("overall_score", 0)
        label_run = f"Quality: {score:.1f}/100"
    else:
        label_run = "Pipeline not run"
    st.markdown(f"<div style='font-size:0.8rem;margin-bottom:6px;color:#8aafcc'><span class='status-dot {dot_run}'></span>Cleaning</div>", unsafe_allow_html=True)
    st.markdown(f"<div style='font-family:DM Mono,monospace;font-size:0.68rem;color:#3d6080;margin-left:14px;margin-bottom:12px'>{label_run}</div>", unsafe_allow_html=True)

    # Undo/Redo
    if st.session_state.undo_manager and st.session_state.run_complete:
        st.markdown("---")
        st.markdown("<div class='section-head' style='font-size:0.7rem;letter-spacing:0.1em;text-transform:uppercase;color:#3d6080'>Time Travel</div>", unsafe_allow_html=True)
        um = st.session_state.undo_manager
        c1, c2 = st.columns(2)
        with c1:
            if st.button("↩ Undo", disabled=not um.can_undo(), use_container_width=True):
                st.session_state.df_cleaned = um.undo(); st.rerun()
        with c2:
            if st.button("↪ Redo", disabled=not um.can_redo(), use_container_width=True):
                st.session_state.df_cleaned = um.redo(); st.rerun()
        st.markdown(f"<div style='font-family:DM Mono,monospace;font-size:0.68rem;color:#3d6080;text-align:center'>Step {um._pointer+1} / {um.depth()}</div>", unsafe_allow_html=True)

    st.markdown("</div>", unsafe_allow_html=True)


# ── PAGE: HOME ────────────────────────────────────────────────────────────────
if "Home" in page:
    st.markdown("""
    <div class="hero-glow">
        <div class="hero-title">Clean Data.<br><span class="hero-accent">Smarter.</span></div>
        <div class="hero-sub">Polars · KNN · IsoForest · TargetEncoder · Lineage · ChunkedIO</div>
        <div style="margin-top:18px">
            <span class="feature-chip">⚡ Polars Backend</span>
            <span class="feature-chip">🧠 Semantic Inference</span>
            <span class="feature-chip">📐 Constraint Learning</span>
            <span class="feature-chip">🔗 Causal Discovery</span>
            <span class="feature-chip">🔄 Undo / Redo</span>
            <span class="feature-chip">🧬 KNN Imputation</span>
            <span class="feature-chip">🌲 Isolation Forest</span>
            <span class="feature-chip">📈 Target Encoding</span>
            <span class="feature-chip">🗺️ Full Lineage Graph</span>
            <span class="feature-chip">📦 Chunked Large Files</span>
            <span class="feature-chip">📊 Quality Scoring</span>
        </div>
    </div>
    """, unsafe_allow_html=True)

    st.markdown("<br>", unsafe_allow_html=True)

    c1, c2, c3 = st.columns(3)
    with c1:
        st.markdown("""
        <div class="stat-card">
            <div class="stat-label">Engine</div>
            <div class="stat-val" style="font-size:1.3rem;color:#00d4ff">Polars</div>
            <div style="font-family:'DM Mono',monospace;font-size:0.72rem;color:#3d6080;margin-top:6px">
                3–50× faster than pandas for large datasets
            </div>
        </div>""", unsafe_allow_html=True)
    with c2:
        st.markdown("""
        <div class="stat-card">
            <div class="stat-label">Modules</div>
            <div class="stat-val">23</div>
            <div style="font-family:'DM Mono',monospace;font-size:0.72rem;color:#3d6080;margin-top:6px">
                Profiler · Semantic · Intelligence · Transform · Validate
            </div>
        </div>""", unsafe_allow_html=True)
    with c3:
        st.markdown("""
        <div class="stat-card">
            <div class="stat-label">Quality Dimensions</div>
            <div class="stat-val">5</div>
            <div style="font-family:'DM Mono',monospace;font-size:0.72rem;color:#3d6080;margin-top:6px">
                Completeness · Uniqueness · Validity · Consistency · Accuracy
            </div>
        </div>""", unsafe_allow_html=True)

    st.markdown("<br>", unsafe_allow_html=True)
    st.markdown("<div class='section-head'>Pipeline Flow</div>", unsafe_allow_html=True)

    steps = [
        ("1", "📂", "Upload", "CSV file with any encoding"),
        ("2", "⚙️", "Configure", "ML task, target col, domain"),
        ("3", "👁️", "Preview", "Inspect & understand data"),
        ("4", "🚀", "Run", "7-module cleaning pipeline"),
        ("5", "📊", "Results", "Quality scores & operations"),
        ("6", "⬇️", "Export", "cleaned.csv + pipeline.json"),
    ]
    cols = st.columns(6)
    for i, (num, icon, title, desc) in enumerate(steps):
        with cols[i]:
            st.markdown(f"""
            <div class="stat-card" style="text-align:center;padding:16px 12px">
                <div style="font-size:1.6rem">{icon}</div>
                <div style="font-family:'DM Mono',monospace;font-size:0.6rem;color:#3d6080;margin:4px 0">{num}</div>
                <div style="font-family:'Syne',sans-serif;font-weight:700;color:#c8d6f0;font-size:0.85rem">{title}</div>
                <div style="font-family:'DM Mono',monospace;font-size:0.65rem;color:#3d6080;margin-top:4px">{desc}</div>
            </div>""", unsafe_allow_html=True)


# ── PAGE: UPLOAD ──────────────────────────────────────────────────────────────
elif "Upload" in page:
    st.markdown("<div class='page-title'>📂 Upload Dataset</div>", unsafe_allow_html=True)
    st.markdown("<div class='page-sub'>Drop your CSV · auto-encoding detection</div>", unsafe_allow_html=True)

    uploaded = st.file_uploader("", type=["csv"], label_visibility="collapsed",
                                 help="UTF-8, latin-1, or any common encoding")

    if uploaded:
        try:
            df = pd.read_csv(uploaded, low_memory=False)
            st.session_state.df_raw = df

            st.markdown(f"""
            <div style="background:linear-gradient(135deg,#0a2e1a,#061810);border:1px solid #00ff8830;border-radius:12px;
                        padding:16px 24px;margin-bottom:20px;font-family:'DM Mono',monospace;font-size:0.82rem;color:#5fff9a">
                ✓ &nbsp; Loaded <strong style="color:#a0ffcc">{df.shape[0]:,} rows</strong> ×
                <strong style="color:#a0ffcc">{df.shape[1]} columns</strong> from
                <strong style="color:#a0ffcc">{uploaded.name}</strong>
            </div>""", unsafe_allow_html=True)

            # Metrics
            null_pct = df.isnull().mean().mean() * 100
            numeric_cols = len(df.select_dtypes(include="number").columns)
            cat_cols = len(df.select_dtypes(include="object").columns)
            m1, m2, m3, m4 = st.columns(4)
            m1.metric("Rows", f"{df.shape[0]:,}")
            m2.metric("Columns", df.shape[1])
            m3.metric("Avg Missing", f"{null_pct:.1f}%")
            m4.metric("Numeric / Cat", f"{numeric_cols} / {cat_cols}")

            st.markdown("<br>", unsafe_allow_html=True)
            tab1, tab2, tab3 = st.tabs(["  DATA PREVIEW  ", "  MISSING VALUES  ", "  COLUMN TYPES  "])

            with tab1:
                st.dataframe(df.head(15), use_container_width=True, height=340)

            with tab2:
                null_df = (df.isnull().sum()
                           .reset_index()
                           .rename(columns={"index": "Column", 0: "Missing"}))
                null_df["Missing %"] = (null_df["Missing"] / len(df) * 100).round(1)
                null_df = null_df[null_df["Missing"] > 0].sort_values("Missing %", ascending=False)
                if len(null_df):
                    # Render custom missing bars
                    for _, row in null_df.iterrows():
                        pct = row["Missing %"]
                        color = "#ff4060" if pct > 60 else "#ffaa40" if pct > 20 else "#00d4ff"
                        st.markdown(f"""
                        <div class="dim-bar" style="margin-bottom:6px">
                            <div style="display:flex;justify-content:space-between;align-items:center">
                                <span style="font-family:'DM Mono',monospace;font-size:0.78rem;color:#a0bcd8">{row['Column']}</span>
                                <span style="font-family:'DM Mono',monospace;font-size:0.72rem;color:{color}">{pct:.1f}% &nbsp;({int(row['Missing'])} rows)</span>
                            </div>
                            <div style="background:#0a111e;border-radius:2px;height:4px;margin-top:8px">
                                <div style="width:{min(pct,100):.1f}%;height:4px;border-radius:2px;background:{color}"></div>
                            </div>
                        </div>""", unsafe_allow_html=True)
                else:
                    st.markdown("""<div style="text-align:center;padding:40px;font-family:'DM Mono',monospace;font-size:0.82rem;color:#00ff88">
                        ✓ No missing values detected
                    </div>""", unsafe_allow_html=True)

            with tab3:
                type_data = []
                for col in df.columns:
                    dtype = str(df[col].dtype)
                    unique = df[col].nunique()
                    sample_vals = df[col].dropna().head(3).tolist()
                    type_data.append({
                        "Column": col, "dtype": dtype,
                        "Unique": unique,
                        "Sample": ", ".join(str(v) for v in sample_vals),
                    })
                st.dataframe(pd.DataFrame(type_data), use_container_width=True, height=360)

        except Exception as e:
            st.error(f"Could not parse file: {e}")
    else:
        st.markdown("""
        <div class="upload-zone">
            <div class="upload-icon">📂</div>
            <div class="upload-title">Drop your CSV here</div>
            <div class="upload-hint">UTF-8 · latin-1 · semicolon / tab delimited · any size</div>
        </div>""", unsafe_allow_html=True)


# ── PAGE: CONFIGURE ───────────────────────────────────────────────────────────
elif "Configure" in page:
    from src.ui.components.configuration import render_configuration
    st.markdown("<div class='page-title'>⚙️ Configure Pipeline</div>", unsafe_allow_html=True)
    st.markdown("<div class='page-sub'>Tune thresholds · missing strategy · outlier sensitivity</div>", unsafe_allow_html=True)
    render_configuration()


# ── PAGE: PREVIEW ─────────────────────────────────────────────────────────────
elif "Preview" in page:
    st.markdown("<div class='page-title'>👁️ Data Preview</div>", unsafe_allow_html=True)
    st.markdown("<div class='page-sub'>Inspect structure before running the pipeline</div>", unsafe_allow_html=True)
    from src.ui.components.preview import render_preview
    render_preview()


# ── PAGE: RUN PIPELINE ────────────────────────────────────────────────────────
elif "Run" in page:
    st.markdown("<div class='page-title'>🚀 Run Pipeline</div>", unsafe_allow_html=True)
    st.markdown("<div class='page-sub'>7-module intelligent cleaning engine</div>", unsafe_allow_html=True)

    if st.session_state.df_raw is None:
        st.markdown("""<div style="background:#1a0e0a;border:1px solid #ff404030;border-radius:12px;
            padding:20px 24px;font-family:'DM Mono',monospace;font-size:0.82rem;color:#ff8080">
            ⚠ &nbsp; No dataset loaded — go to <strong>Upload Data</strong> first.
        </div>""", unsafe_allow_html=True)
    else:
        df = st.session_state.df_raw
        config = load_config()

        st.markdown("<div class='run-config-card'>", unsafe_allow_html=True)
        st.markdown("<div class='section-head'>Pipeline Settings</div>", unsafe_allow_html=True)

        c1, c2 = st.columns(2)
        with c1:
            ml_task = st.selectbox("ML Task",
                ["auto", "classification", "regression", "clustering"],
                help="Affects target detection and encoding strategy")
        with c2:
            target_options = ["(auto-detect)"] + list(df.columns)
            target_sel = st.selectbox("Target Column", target_options,
                help="The column you want to predict")
            target_col = None if target_sel == "(auto-detect)" else target_sel

        c3, c4 = st.columns(2)
        with c3:
            run_causal = st.checkbox("🔗 Causal Inference", value=False,
                help="Discovers cause-effect relationships (adds ~10s)")
        with c4:
            run_rules = st.checkbox("⚖️ Hard Rule Engine", value=True,
                help="Enforces domain_rules.yaml constraints")

        st.markdown("</div>", unsafe_allow_html=True)

        # Dataset at-a-glance
        c_info1, c_info2, c_info3 = st.columns(3)
        c_info1.metric("Input Rows", f"{len(df):,}")
        c_info2.metric("Input Cols", df.shape[1])
        c_info3.metric("Missing Cells", f"{df.isnull().sum().sum():,}")

        st.markdown("<br>", unsafe_allow_html=True)

        if st.button("▶  Start Cleaning Pipeline", type="primary", use_container_width=True):
            import tempfile
            from src.core.orchestrator import Orchestrator
            from src.core.undo_manager import UndoManager

            output_dir = ROOT / "outputs"
            orch = Orchestrator(config, output_dir=output_dir, interactive=False)

            progress = st.progress(0)
            status = st.empty()

            steps_labels = [
                "Loading & profiling data...",
                "Running semantic analysis...",
                "Learning constraints...",
                "Handling missing values...",
                "Processing outliers...",
                "Encoding & feature engineering...",
                "Validating quality...",
                "Saving outputs...",
            ]

            with st.spinner(""):
                status.markdown(f"<div style='font-family:DM Mono,monospace;font-size:0.8rem;color:#00d4ff'>{steps_labels[0]}</div>", unsafe_allow_html=True)
                st.session_state.df_original_copy = df.copy()

                with tempfile.NamedTemporaryFile(suffix=".csv", delete=False) as tmp:
                    df.to_csv(tmp.name, index=False)
                    tmp_path = tmp.name

                for i, lbl in enumerate(steps_labels[1:], 1):
                    progress.progress(i / len(steps_labels))
                    status.markdown(f"<div style='font-family:DM Mono,monospace;font-size:0.8rem;color:#00d4ff'>{lbl}</div>", unsafe_allow_html=True)

                result = orch.run(tmp_path, ml_task=ml_task, target_col=target_col)
                progress.progress(1.0)

            cleaned_path = output_dir / "cleaned_data" / "cleaned.csv"
            df_clean = pd.read_csv(cleaned_path)

            um = UndoManager()
            um.save(df.copy(), "original")
            um.save(df_clean.copy(), "after_cleaning")
            st.session_state.undo_manager = um

            st.session_state.df_cleaned = df_clean
            st.session_state.run_complete = True
            st.session_state.operation_log = orch.operation_log
            st.session_state.quality_report = orch.quality_report
            st.session_state.column_meta = orch.column_meta
            st.session_state.target_col = orch.target_col

            if run_rules:
                from src.intelligence.rule_engine import RuleEngine
                engine = RuleEngine(config)
                if engine.has_rules():
                    df_clean, violations = engine.enforce(df_clean)
                    st.session_state.df_cleaned = df_clean

            if run_causal:
                from src.intelligence.causal_inference import CausalInference
                causal = CausalInference(config)
                st.session_state.causal_result = causal.discover(df_clean, orch.column_meta, orch.target_col)

            from src.intelligence.anomaly_explainer import AnomalyExplainer
            explainer = AnomalyExplainer(config)
            st.session_state.anomaly_explanations = explainer.explain_outliers(
                df_clean, orch.column_meta, orch.operation_log)

            status.empty()
            score = result['quality_score']
            score_color = "#00ff88" if score >= 80 else "#ffaa40" if score >= 60 else "#ff4060"

            st.markdown(f"""
            <div style="background:linear-gradient(135deg,#0a2e1a,#061810);border:1px solid #00ff8840;
                        border-radius:14px;padding:24px 28px;margin-top:16px">
                <div style="font-family:'Syne',sans-serif;font-size:1.1rem;font-weight:800;color:#00ff88;margin-bottom:14px">
                    ✓ Pipeline Complete
                </div>
                <div style="display:grid;grid-template-columns:1fr 1fr 1fr 1fr;gap:16px">
                    <div>
                        <div style="font-family:'DM Mono',monospace;font-size:0.65rem;color:#3d6080;text-transform:uppercase;letter-spacing:0.1em">Quality Score</div>
                        <div style="font-family:'Syne',sans-serif;font-size:1.6rem;font-weight:800;color:{score_color}">{score:.1f}<span style="font-size:0.9rem;color:#3d6080">/100</span></div>
                    </div>
                    <div>
                        <div style="font-family:'DM Mono',monospace;font-size:0.65rem;color:#3d6080;text-transform:uppercase;letter-spacing:0.1em">Shape Change</div>
                        <div style="font-family:'Syne',sans-serif;font-size:1rem;font-weight:700;color:#c8d6f0;margin-top:4px">{result['shape_before']} → {result['shape_after']}</div>
                    </div>
                    <div>
                        <div style="font-family:'DM Mono',monospace;font-size:0.65rem;color:#3d6080;text-transform:uppercase;letter-spacing:0.1em">Operations</div>
                        <div style="font-family:'Syne',sans-serif;font-size:1.6rem;font-weight:800;color:#00d4ff">{result['operations']}</div>
                    </div>
                    <div>
                        <div style="font-family:'DM Mono',monospace;font-size:0.65rem;color:#3d6080;text-transform:uppercase;letter-spacing:0.1em">Output</div>
                        <div style="font-family:'DM Mono',monospace;font-size:0.72rem;color:#5aafcc;margin-top:6px">outputs/cleaned_data/</div>
                    </div>
                </div>
            </div>""", unsafe_allow_html=True)
            st.balloons()


# ── PAGE: RESULTS ─────────────────────────────────────────────────────────────
elif "Results" in page:
    st.markdown("<div class='page-title'>📊 Results</div>", unsafe_allow_html=True)
    st.markdown("<div class='page-sub'>Quality scores · operations · visualizations · export</div>", unsafe_allow_html=True)

    if not st.session_state.run_complete:
        st.info("Run the cleaning pipeline first.")
    else:
        df_raw = st.session_state.df_raw
        df_clean = st.session_state.df_cleaned
        quality = st.session_state.quality_report.get("quality", {})
        ops = st.session_state.operation_log

        overall = quality.get("overall_score", 0)
        score_color = "#00ff88" if overall >= 80 else "#ffaa40" if overall >= 60 else "#ff4060"
        dims = quality.get("dimensions", {})

        # Score + dimensions
        sc, dim_col = st.columns([1, 2])
        with sc:
            st.markdown(f"""
            <div class="stat-card" style="text-align:center;padding:32px">
                <div class="stat-label">Overall Quality</div>
                <div style="font-family:'Syne',sans-serif;font-size:3rem;font-weight:800;color:{score_color};margin:8px 0">{overall:.0f}</div>
                <div style="font-family:'DM Mono',monospace;font-size:0.75rem;color:#3d6080">/ 100</div>
            </div>""", unsafe_allow_html=True)

        with dim_col:
            for dim, score in dims.items():
                col = "#00ff88" if score >= 80 else "#ffaa40" if score >= 60 else "#ff4060"
                st.markdown(f"""
                <div class="dim-bar">
                    <div style="display:flex;justify-content:space-between">
                        <span style="font-family:'DM Mono',monospace;font-size:0.75rem;color:#8aafcc">{dim}</span>
                        <span style="font-family:'DM Mono',monospace;font-size:0.75rem;color:{col};font-weight:500">{score:.0f}</span>
                    </div>
                    <div style="background:#0a111e;border-radius:2px;height:3px;margin-top:6px">
                        <div style="width:{score:.0f}%;height:3px;border-radius:2px;background:{col}"></div>
                    </div>
                </div>""", unsafe_allow_html=True)

        st.markdown("<br>", unsafe_allow_html=True)

        # Shape metrics
        m1, m2, m3, m4, m5 = st.columns(5)
        m1.metric("Rows Before", f"{len(df_raw):,}")
        m2.metric("Rows After", f"{len(df_clean):,}", delta=f"-{len(df_raw)-len(df_clean)}")
        m3.metric("Cols Before", df_raw.shape[1])
        m4.metric("Cols After", df_clean.shape[1], delta=df_clean.shape[1]-df_raw.shape[1])
        m5.metric("Operations", len(ops))

        st.markdown("<br>", unsafe_allow_html=True)
        tab1, tab2, tab3, tab4 = st.tabs(["  CLEANED DATA  ", "  OPERATIONS LOG  ", "  COLUMN ANALYSIS  ", "  VISUALIZATIONS  "])

        with tab1:
            st.dataframe(df_clean.head(25), use_container_width=True, height=380)
            csv_bytes = df_clean.to_csv(index=False).encode("utf-8")
            st.download_button("⬇  Download cleaned.csv", csv_bytes,
                               "cleaned.csv", "text/csv", use_container_width=True)

        with tab2:
            OP_ICONS = {"Imputation": "💉", "DomainViolation": "🚫", "Deduplication": "♻️",
                        "DropHighMissingCols": "🗑️", "TypeConversion": "🔄", "OneHotEncoding": "🔢",
                        "LabelEncoding": "🏷️", "FrequencyEncoding": "📊", "OutlierCapping": "📐",
                        "Whitespace": "✂️", "BinaryEncoding": "⚡", "AggregateFeatures": "➕",
                        "DateFeatureExtraction": "📅", "FormatStandardize": "🧹", "HardRule": "⚖️"}
            for op in ops:
                icon = OP_ICONS.get(op["operation"], "⚙️")
                rows_tag = f'<span class="tag">{op.get("rows_affected",0)} rows</span>' if op.get("rows_affected", 0) else ""
                method_tag = f'<span class="tag">{op.get("method","")}</span>' if op.get("method") else ""
                st.markdown(f"""
                <div class="op-row">
                    <span style="margin-right:8px">{icon}</span>
                    <span class="op-name">{op["operation"]}</span>
                    <span style="color:#5a7a96;margin:0 8px">·</span>
                    <span style="color:#8aafcc">{str(op.get("column",""))}</span>
                    <span style="color:#5a7a96;margin:0 8px">—</span>
                    <span style="color:#6888aa;font-size:0.8rem">{op.get("action","")}</span>
                    <span style="float:right">{rows_tag}{method_tag}</span>
                </div>""", unsafe_allow_html=True)

        with tab3:
            meta = st.session_state.column_meta
            if meta:
                rows = []
                for col, m in meta.items():
                    flags = []
                    if m.get("is_numeric"):    flags.append("numeric")
                    if m.get("is_categorical"): flags.append("categorical")
                    if m.get("is_datetime"):   flags.append("datetime")
                    if m.get("is_boolean"):    flags.append("boolean")
                    if m.get("is_id"):         flags.append("id")
                    rows.append({
                        "Column": col,
                        "Semantic Type": m.get("semantic_type", "?"),
                        "Flags": " ".join(flags),
                        "Null %": f"{m.get('null_pct',0):.1f}%",
                        "Unique": m.get("unique_count", "-"),
                        "Bounds": str(m.get("domain_bounds", "-")),
                    })
                st.dataframe(pd.DataFrame(rows), use_container_width=True, height=360)

        with tab4:
            viz_dir = ROOT / "outputs" / "visualizations"
            if viz_dir.exists():
                imgs = sorted(viz_dir.glob("*.png"))
                if imgs:
                    for i in range(0, len(imgs), 2):
                        cols = st.columns(2)
                        for j, img in enumerate(imgs[i:i+2]):
                            with cols[j]:
                                st.image(str(img), caption=img.stem.replace("_"," ").title(),
                                         use_column_width=True)
                else:
                    st.info("No visualizations generated.")
            else:
                st.info("Visualizations folder not found.")


# ── PAGE: DIFF VIEW ───────────────────────────────────────────────────────────
elif "Diff" in page:
    st.markdown("<div class='page-title'>🔍 Diff View</div>", unsafe_allow_html=True)
    st.markdown("<div class='page-sub'>Before vs after — column by column comparison</div>", unsafe_allow_html=True)
    if not st.session_state.run_complete:
        st.info("Run the pipeline first.")
    else:
        from src.ui.components.diff_view import render_diff_view
        render_diff_view(
            st.session_state.df_original_copy,
            st.session_state.df_cleaned,
            st.session_state.operation_log,
        )


# ── PAGE: LINEAGE ─────────────────────────────────────────────────────────────
elif "Lineage" in page:
    st.markdown("<div class='page-title'>🗺️ Data Lineage</div>", unsafe_allow_html=True)
    st.markdown("<div class='page-sub'>Full transformation graph — powered by LineageTracker v4</div>", unsafe_allow_html=True)

    if not st.session_state.run_complete:
        st.info("Run the pipeline first.")
    else:
        import json as _json
        from pathlib import Path as _Path

        # ── Summary metrics from lineage JSON ────────────────────────
        lineage_path = ROOT / "outputs" / "reports" / "lineage.json"
        lineage_data = None
        if lineage_path.exists():
            with open(lineage_path) as _f:
                lineage_data = _json.load(_f)

        if lineage_data:
            summary = lineage_data.get("summary", {})
            m1, m2, m3, m4 = st.columns(4)
            m1.metric("Nodes tracked", summary.get("total_nodes", 0))
            m2.metric("Columns tracked", summary.get("columns_tracked", 0))
            dropped = summary.get("dropped_columns", [])
            m3.metric("Columns dropped", len(dropped))
            stages = summary.get("stages", {})
            m4.metric("Pipeline stages", len(stages))

            st.markdown("<br>", unsafe_allow_html=True)

        # ── Tabs: column history | mermaid | JSON ─────────────────────
        tab_hist, tab_mermaid, tab_json = st.tabs(["  COLUMN HISTORY  ", "  MERMAID DIAGRAM  ", "  RAW JSON  "])

        with tab_hist:
            ops = st.session_state.operation_log
            col_ops = {}
            for op in ops:
                col = op.get("column", "ALL")
                col_ops.setdefault(col, []).append(op)

            OP_ICONS = {"Imputation": "💉", "DomainViolation": "🚫", "Deduplication": "♻️",
                        "DropHighMissingCols": "🗑️", "TypeConversion": "🔄", "OutlierCapping": "📐",
                        "IsolationForestOutlier": "🌲", "BinaryEncoding": "⚡",
                        "OneHotEncoding": "🔢", "LabelEncoding": "🏷️", "TargetEncoding": "🎯",
                        "HardRule": "⚖️", "KNN": "🧬"}

            search = st.text_input("", placeholder="Filter columns...", label_visibility="collapsed")
            filtered = {k: v for k, v in col_ops.items() if search.lower() in k.lower()} if search else col_ops

            for col, ops_list in filtered.items():
                with st.expander(f"**{col}** — {len(ops_list)} transformation{'s' if len(ops_list)>1 else ''}"):
                    for op in ops_list:
                        icon = OP_ICONS.get(op["operation"], "⚙️")
                        st.markdown(f"""
                        <div style="display:flex;align-items:flex-start;padding:8px 0;border-bottom:1px solid #1a2540">
                            <span style="font-size:1.1rem;margin-right:12px">{icon}</span>
                            <div>
                                <div style="font-family:'DM Mono',monospace;font-size:0.75rem;color:#00d4ff">{op['operation']}</div>
                                <div style="font-size:0.82rem;color:#8aafcc;margin-top:2px">{op.get('action','')}</div>
                                {f'<div style="font-family:DM Mono,monospace;font-size:0.68rem;color:#3d6080;margin-top:3px">{op.get("details","")}</div>' if op.get("details") else ""}
                            </div>
                            <div style="margin-left:auto;text-align:right">
                                {f'<span class="tag">{op.get("rows_affected")} rows</span>' if op.get("rows_affected") else ""}
                                {f'<span class="tag">{op.get("method")}</span>' if op.get("method") else ""}
                            </div>
                        </div>""", unsafe_allow_html=True)

        with tab_mermaid:
            st.caption("Copy and paste at [mermaid.live](https://mermaid.live) to render the full graph")
            if lineage_data and lineage_data.get("mermaid"):
                st.code(lineage_data["mermaid"], language="text")
                st.download_button(
                    "⬇  Download lineage.json",
                    data=_json.dumps(lineage_data, indent=2),
                    file_name="lineage.json", mime="application/json",
                    use_container_width=True
                )
            else:
                # Fallback: build mermaid from op log
                lines = ["graph LR"]
                for col, ops_list in col_ops.items():
                    safe = col.replace(" ","_").replace("-","_")
                    lines.append(f'    {safe}_orig["{col} (original)"]')
                    prev = f"{safe}_orig"
                    for i, op in enumerate(ops_list):
                        nid = f"{safe}_op{i}"
                        lines.append(f'    {nid}["{op["operation"]}"]')
                        lines.append(f"    {prev} --> {nid}")
                        prev = nid
                    lines.append(f'    {prev} --> {safe}_clean["{col} (clean)"]')
                st.code("\n".join(lines), language="text")

        with tab_json:
            if lineage_data:
                nodes = lineage_data.get("nodes", [])
                st.markdown(f"<div style='font-family:DM Mono,monospace;font-size:0.75rem;color:#3d6080'>{len(nodes)} nodes in graph</div>", unsafe_allow_html=True)
                node_rows = [{"column": n["column"], "stage": n["stage"], "operation": n["operation"]} for n in nodes]
                st.dataframe(pd.DataFrame(node_rows), use_container_width=True, height=400)
            else:
                st.info("lineage.json not found — run pipeline first.")


# ── PAGE: CAUSAL ──────────────────────────────────────────────────────────────
elif "Causal" in page:
    st.markdown("<div class='page-title'>🔗 Causal Inference</div>", unsafe_allow_html=True)
    st.markdown("<div class='page-sub'>Cause-effect relationships discovered in your data</div>", unsafe_allow_html=True)

    if not st.session_state.run_complete:
        st.info("Run the pipeline first.")
    elif not st.session_state.causal_result:
        st.markdown("""<div class="stat-card" style="text-align:center;padding:32px">
            <div style="font-size:2rem;margin-bottom:12px">🔗</div>
            <div style="font-family:'Syne',sans-serif;font-weight:700;color:#c8d6f0">Causal analysis not run</div>
            <div style="font-family:'DM Mono',monospace;font-size:0.75rem;color:#3d6080;margin-top:8px">
                Re-run the pipeline with <strong style="color:#00d4ff">Causal Inference</strong> enabled
            </div>
        </div>""", unsafe_allow_html=True)
    else:
        result = st.session_state.causal_result
        edges = result.get("edges", [])
        col_a, col_b = st.columns([3, 1])
        with col_a:
            st.markdown(f"<div style='font-family:DM Mono,monospace;font-size:0.75rem;color:#3d6080'>Method: <span style='color:#00d4ff'>{result.get('method')}</span> · Columns analyzed: {len(result.get('columns_analyzed',[]))}</div>", unsafe_allow_html=True)

        if not edges:
            st.info("No significant causal relationships found.")
        else:
            for e in edges:
                arrow = "→" if e["type"] in ("causal","likely_causal") else "↔"
                conf_color = "#00ff88" if e["confidence"] > 0.7 else "#ffaa40" if e["confidence"] > 0.5 else "#ff4060"
                st.markdown(f"""
                <div class="stat-card" style="padding:16px 20px;margin-bottom:8px">
                    <div style="display:flex;align-items:center;gap:12px">
                        <span style="font-family:'Syne',sans-serif;font-weight:700;color:#00d4ff;font-size:0.95rem">{e['cause']}</span>
                        <span style="color:#3d6080;font-size:1.2rem">{arrow}</span>
                        <span style="font-family:'Syne',sans-serif;font-weight:700;color:#c8d6f0;font-size:0.95rem">{e['effect']}</span>
                        <span class="tag" style="margin-left:auto">{e['type']}</span>
                        <span style="font-family:'DM Mono',monospace;font-size:0.72rem;color:{conf_color}">conf {e['confidence']:.2f}</span>
                        <span style="font-family:'DM Mono',monospace;font-size:0.72rem;color:#3d6080">corr {e['correlation']:.3f}</span>
                    </div>
                    {f'<div style="font-size:0.75rem;color:#5a7a96;margin-top:6px;font-style:italic">{e.get("note","")}</div>' if e.get("note") else ""}
                </div>""", unsafe_allow_html=True)

        # Anomaly explanations
        if st.session_state.anomaly_explanations:
            st.markdown("<br><div class='section-head'>Anomaly Explanations</div>", unsafe_allow_html=True)
            for exp in st.session_state.anomaly_explanations:
                with st.expander(f"**{exp['column']}** — {exp['n_outliers']} outliers (z = {exp['z_score']})"):
                    st.markdown(f"<div style='font-size:0.88rem;color:#a0bcd8;line-height:1.6'>{exp['explanation']}</div>", unsafe_allow_html=True)
                    if exp.get("cross_column_context"):
                        st.markdown(f"<div style='font-family:DM Mono,monospace;font-size:0.72rem;color:#3d6080;margin-top:8px'>Cross-column: {exp['cross_column_context']}</div>", unsafe_allow_html=True)


# ── PAGE: FEEDBACK ────────────────────────────────────────────────────────────
elif "Feedback" in page:
    st.markdown("<div class='page-title'>💬 Feedback & Learning</div>", unsafe_allow_html=True)
    st.markdown("<div class='page-sub'>Rate operations · teach the knowledge base</div>", unsafe_allow_html=True)
    from src.ui.components.feedback_ui import render_feedback_ui
    render_feedback_ui()
