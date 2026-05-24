"""
business_rules.py — AutoCleanML v4
Full Business Rules editor page component.
"""
from __future__ import annotations
import streamlit as st
import yaml
import io
from pathlib import Path

# ── import library ──────────────────────────────────────────────────────────
try:
    from src.intelligence.domain_rules_library import DomainRulesLibrary, DOMAIN_CATALOG
except ImportError:
    import sys
    ROOT = Path(__file__).parent.parent.parent.parent
    sys.path.insert(0, str(ROOT))
    from src.intelligence.domain_rules_library import DomainRulesLibrary, DOMAIN_CATALOG

_lib = DomainRulesLibrary()

RULE_TYPES = ["range", "positive", "not_null", "enum", "regex", "date_order", "custom"]
SEVERITY_OPTIONS = ["error", "warning"]
FIX_OPTIONS = ["set_null", "clip", "drop_row"]

TYPE_ICONS = {
    "range":      "↔",
    "positive":   "➕",
    "not_null":   "🚫",
    "enum":       "📋",
    "regex":      "🔤",
    "date_order": "📅",
    "custom":     "✏️",
}

SEVERITY_COLORS = {
    "error":   "#ff4060",
    "warning": "#ffaa40",
}

# ── helpers ─────────────────────────────────────────────────────────────────

def _rule_key(r: dict) -> str:
    return f"{r.get('column','')}|{r.get('type','')}"

def _rule_description(r: dict) -> str:
    t = r.get("type", "")
    if t == "range":
        return f"[{r.get('min', '?')}, {r.get('max', '?')}]"
    if t == "positive":
        return "> 0"
    if t == "not_null":
        return "must not be null"
    if t == "enum":
        vals = r.get("values", [])
        return ", ".join(str(v) for v in vals[:4]) + ("…" if len(vals) > 4 else "")
    if t == "regex":
        return r.get("pattern", "")[:40]
    if t == "date_order":
        return f"before {r.get('before', '?')}"
    if t == "custom":
        return r.get("expression", "")[:40]
    return ""

# ── main render ──────────────────────────────────────────────────────────────

def render_business_rules():
    """Render the full Business Rules page."""

    _ensure_session_state()

    st.markdown("<div class='page-title'>📋 Business Rules</div>", unsafe_allow_html=True)
    st.markdown(
        "<div class='page-sub'>Select your industry domain · review constraints · add company policies</div>",
        unsafe_allow_html=True,
    )

    # ── Tabs ────────────────────────────────────────────────────────────────
    tab_domain, tab_rules, tab_add, tab_export = st.tabs([
        "  🌐 Domain Selector  ",
        "  📜 Active Rules  ",
        "  ➕ Add Custom Rule  ",
        "  📤 Export / Import  ",
    ])

    with tab_domain:
        _render_domain_selector()

    with tab_rules:
        _render_rules_table()

    with tab_add:
        _render_add_rule_form()

    with tab_export:
        _render_export_import()


# ── Section: domain selector ─────────────────────────────────────────────────

def _render_domain_selector():
    st.markdown("""
    <div class='section-head'>Choose Your Industry Domain</div>
    <div style='font-family:"DM Mono",monospace;font-size:0.78rem;color:#3d6080;margin-bottom:20px'>
        Selecting a domain loads its standard business rules. You can then add or
        override rules using the <strong style='color:#00d4ff'>Add Custom Rule</strong> tab.
    </div>
    """, unsafe_allow_html=True)

    domains = _lib.get_available_domains()
    selected = st.session_state.get("domain", "generic")

    # 3-column grid of domain cards
    cols = st.columns(3)
    for i, d in enumerate(domains):
        with cols[i % 3]:
            is_selected = d["key"] == selected
            color  = d.get("color", "#1a2e4a")
            border = color if is_selected else "#1a2e4a"
            glow   = f"0 0 18px {color}50" if is_selected else "none"
            active_badge = "<span style='font-family:DM Mono,monospace;font-size:0.62rem;color:#00ff88'>● ACTIVE</span>" if is_selected else ""

            with st.container():
                st.markdown(f"""
                <div style="background:linear-gradient(135deg,{'#0f1e38' if is_selected else '#0d1828'},#080c14);
                            border:2px solid {border};border-radius:14px;padding:18px;
                            box-shadow:{glow};transition:all 0.3s;margin-bottom:8px">
                    <div style="font-size:1.8rem;margin-bottom:6px">{d['icon']}</div>
                    <div style="font-family:'Syne',sans-serif;font-weight:700;color:#c8d6f0;font-size:0.88rem;line-height:1.3">{d['display_name']}</div>
                    <div style="font-family:'DM Mono',monospace;font-size:0.62rem;color:#3d6080;margin-top:5px;line-height:1.4">{d['description']}</div>
                    <div style="margin-top:10px;display:flex;align-items:center;gap:8px">
                        <span style="font-family:'DM Mono',monospace;font-size:0.65rem;color:{color}">{d['rule_count']} rules</span>
                        {active_badge}
                    </div>
                </div>""", unsafe_allow_html=True)

                btn_label = "✓ Active" if is_selected else f"Select {d['icon']}"
                if st.button(btn_label, key=f"domain_btn_{d['key']}", use_container_width=True):
                    st.session_state.domain = d["key"]
                    domain_rules = _lib.load_domain_rules(d["key"])
                    custom_rules = st.session_state.get("custom_rules", [])
                    st.session_state.active_rules = _lib.merge_rules(domain_rules, custom_rules)
                    st.success(f"Domain set to **{d['display_name']}** — {len(domain_rules)} rules loaded.")
                    st.rerun()

    # Info banner about current domain
    if selected and selected != "none":
        info = DOMAIN_CATALOG.get(selected, {})
        active = st.session_state.get("active_rules", [])
        custom = st.session_state.get("custom_rules", [])
        st.markdown(f"""
        <div style="background:linear-gradient(135deg,#0a1828,#080c14);border:1px solid
                    {info.get('color','#1a2e4a')}44;border-radius:12px;padding:16px 20px;margin-top:12px">
            <span style="font-size:1.2rem">{info.get('icon','🌐')}</span>
            <span style="font-family:'Syne',sans-serif;font-weight:700;color:#c8d6f0;margin-left:10px">{info.get('display_name','')}</span>
            <span style="font-family:'DM Mono',monospace;font-size:0.72rem;color:#3d6080;margin-left:16px">
                {len(active)} active rules &nbsp;·&nbsp; {len(custom)} custom overrides
            </span>
        </div>
        """, unsafe_allow_html=True)


# ── Section: rules table ─────────────────────────────────────────────────────

def _render_rules_table():
    active  = st.session_state.get("active_rules", [])
    custom_keys = {_rule_key(r) for r in st.session_state.get("custom_rules", [])}

    if not active:
        _no_rules_hint()
        return

    # Filter controls
    c1, c2, c3 = st.columns([2, 1, 1])
    with c1:
        search = st.text_input("", placeholder="🔍  Filter by column name…", label_visibility="collapsed", key="rule_search")
    with c2:
        sev_filter = st.selectbox("Severity", ["All", "error", "warning"], label_visibility="collapsed", key="rule_sev")
    with c3:
        type_filter = st.selectbox("Type", ["All"] + RULE_TYPES, label_visibility="collapsed", key="rule_type")

    filtered = [
        r for r in active
        if (not search or search.lower() in r.get("column", "").lower())
        and (sev_filter == "All" or r.get("severity") == sev_filter)
        and (type_filter == "All" or r.get("type") == type_filter)
    ]

    st.markdown(f"""
    <div style='font-family:"DM Mono",monospace;font-size:0.72rem;color:#3d6080;margin:8px 0 14px'>
        Showing {len(filtered)} / {len(active)} rules
    </div>""", unsafe_allow_html=True)

    # Rule rows
    to_delete = None
    for i, rule in enumerate(filtered):
        is_custom = _rule_key(rule) in custom_keys
        sev_col   = SEVERITY_COLORS.get(rule.get("severity", "warning"), "#3d6080")
        type_icon = TYPE_ICONS.get(rule.get("type", ""), "⚙️")
        badge = '<span style="font-family:DM Mono,monospace;font-size:0.6rem;background:#0a2030;border:1px solid #00d4ff44;color:#00d4ff;padding:1px 7px;border-radius:10px;margin-left:8px">custom</span>' if is_custom else ""

        st.markdown(f"""
        <div class="op-row" style="display:flex;align-items:center;justify-content:space-between;padding:12px 16px;margin-bottom:6px">
            <div style="display:flex;align-items:center;gap:10px;flex:1">
                <span style="font-size:1rem">{type_icon}</span>
                <div>
                    <span class="op-name">{rule.get('column','?')}</span>{badge}
                    <span style="color:#5a7a96;margin:0 8px">·</span>
                    <span style="font-family:'DM Mono',monospace;font-size:0.7rem;color:#6888aa">{rule.get('type','')}</span>
                    <span style="color:#5a7a96;margin:0 8px">—</span>
                    <span style="font-size:0.8rem;color:#8aafcc">{_rule_description(rule)}</span>
                </div>
            </div>
            <div style="display:flex;align-items:center;gap:10px">
                <span style="font-family:'DM Mono',monospace;font-size:0.68rem;color:{sev_col}">{rule.get('severity','?')}</span>
                <span class="tag">{rule.get('fix','set_null')}</span>
            </div>
        </div>""", unsafe_allow_html=True)

        if is_custom:
            col_del1, col_del2 = st.columns([5, 1])
            with col_del2:
                if st.button("🗑", key=f"del_rule_{i}", help="Delete this custom rule"):
                    to_delete = _rule_key(rule)

    if to_delete:
        st.session_state.custom_rules = [
            r for r in st.session_state.custom_rules if _rule_key(r) != to_delete
        ]
        domain_rules = _lib.load_domain_rules(st.session_state.get("domain", "generic"))
        st.session_state.active_rules = _lib.merge_rules(domain_rules, st.session_state.custom_rules)
        st.success("Custom rule removed.")
        st.rerun()


# ── Section: add custom rule ─────────────────────────────────────────────────

def _render_add_rule_form():
    st.markdown("<div class='section-head'>Add / Override a Rule</div>", unsafe_allow_html=True)
    st.markdown("""
    <div style='font-family:"DM Mono",monospace;font-size:0.75rem;color:#3d6080;margin-bottom:20px'>
        Custom rules override domain rules for the same (column, type) pair.
        They persist in your session and can be exported as YAML.
    </div>""", unsafe_allow_html=True)

    with st.form("add_rule_form", clear_on_submit=True):
        c1, c2 = st.columns(2)
        with c1:
            col_name = st.text_input("Column name *", placeholder="e.g. credit_score")
        with c2:
            rule_type = st.selectbox("Rule type *", RULE_TYPES,
                format_func=lambda t: f"{TYPE_ICONS.get(t,'⚙️')} {t}")

        desc = st.text_input("Description", placeholder="Human-readable explanation of this rule")

        c3, c4 = st.columns(2)
        with c3:
            severity = st.selectbox("Severity", SEVERITY_OPTIONS)
        with c4:
            fix = st.selectbox("Fix strategy", FIX_OPTIONS,
                help="set_null: replace with NaN | clip: clamp to boundary | drop_row: remove row")

        # Conditional fields
        rule_dict: dict = {}
        if rule_type == "range":
            r1, r2 = st.columns(2)
            with r1:
                min_val = st.number_input("Min value", value=0.0, format="%.4f")
            with r2:
                max_val = st.number_input("Max value", value=100.0, format="%.4f")
            rule_dict = {"min": min_val, "max": max_val}

        elif rule_type == "enum":
            values_raw = st.text_input("Allowed values (comma-separated)", placeholder="Active, Inactive, Closed")
            rule_dict = {"values": [v.strip() for v in values_raw.split(",") if v.strip()]}

        elif rule_type == "regex":
            pattern = st.text_input("Regex pattern", placeholder=r"^[A-Z]{5}[0-9]{4}[A-Z]$")
            rule_dict = {"pattern": pattern}

        elif rule_type == "date_order":
            before_col = st.text_input("Must be before column", placeholder="e.g. loan_end_date")
            rule_dict = {"before": before_col}

        elif rule_type == "custom":
            expression = st.text_area("Expression (pandas .eval())", placeholder="revenue >= cost",
                height=80)
            rule_dict = {"expression": expression}

        submitted = st.form_submit_button("➕ Add Rule", type="primary", use_container_width=True)

        if submitted:
            if not col_name.strip():
                st.error("Column name is required.")
            else:
                new_rule = {
                    "column":      col_name.strip(),
                    "type":        rule_type,
                    "severity":    severity,
                    "fix":         fix,
                    "description": desc.strip(),
                    **rule_dict,
                }
                # Add to custom rules
                existing = st.session_state.get("custom_rules", [])
                # Remove any duplicate
                existing = [r for r in existing if _rule_key(r) != _rule_key(new_rule)]
                existing.append(new_rule)
                st.session_state.custom_rules = existing
                # Rebuild active rules
                domain_rules = _lib.load_domain_rules(st.session_state.get("domain", "generic"))
                st.session_state.active_rules = _lib.merge_rules(domain_rules, existing)
                st.success(f"✓ Rule added for **{col_name}** ({rule_type}). Go to *Active Rules* to review.")

    # Preview custom rules list
    custom = st.session_state.get("custom_rules", [])
    if custom:
        st.markdown(f"""
        <div style='font-family:"DM Mono",monospace;font-size:0.72rem;color:#3d6080;margin-top:20px'>
            {len(custom)} custom rule(s) in this session
        </div>""", unsafe_allow_html=True)
        for r in custom:
            st.markdown(f"""
            <div class="op-row" style="display:flex;align-items:center;gap:10px;padding:10px 14px;margin-bottom:4px">
                <span>{TYPE_ICONS.get(r.get('type',''), '⚙️')}</span>
                <span class="op-name">{r.get('column','?')}</span>
                <span style="color:#5a7a96">·</span>
                <span style="font-size:0.78rem;color:#6888aa">{r.get('type','')}</span>
                <span style="color:#5a7a96">—</span>
                <span style="font-size:0.78rem;color:#8aafcc">{_rule_description(r)}</span>
                <span class="tag" style="margin-left:auto">{r.get('severity','')}</span>
            </div>""", unsafe_allow_html=True)


# ── Section: export / import ─────────────────────────────────────────────────

def _render_export_import():
    st.markdown("<div class='section-head'>Export & Import Rules</div>", unsafe_allow_html=True)

    active  = st.session_state.get("active_rules", [])
    domain  = st.session_state.get("domain", "generic")
    custom  = st.session_state.get("custom_rules", [])

    ec1, ec2 = st.columns(2)

    with ec1:
        st.markdown("""
        <div style='font-family:"DM Mono",monospace;font-size:0.75rem;color:#3d6080;margin-bottom:12px'>
            Export all active rules (domain + custom) as YAML for version control or sharing.
        </div>""", unsafe_allow_html=True)

        if active:
            yaml_str  = _lib.rules_to_yaml(active, domain)
            st.download_button(
                "⬇  Export Active Rules (YAML)",
                data=yaml_str,
                file_name=f"business_rules_{domain}.yaml",
                mime="text/yaml",
                use_container_width=True,
            )
        else:
            st.info("No active rules to export. Select a domain first.")

        if custom:
            custom_yaml = _lib.rules_to_yaml(custom, "custom_only")
            st.download_button(
                "⬇  Export Custom Rules Only (YAML)",
                data=custom_yaml,
                file_name="custom_rules.yaml",
                mime="text/yaml",
                use_container_width=True,
            )

    with ec2:
        st.markdown("""
        <div style='font-family:"DM Mono",monospace;font-size:0.75rem;color:#3d6080;margin-bottom:12px'>
            Import an existing company policy YAML to add rules to this session.
        </div>""", unsafe_allow_html=True)

        uploaded = st.file_uploader("Upload rules YAML", type=["yaml", "yml"],
                                    label_visibility="collapsed", key="rules_upload")
        if uploaded:
            try:
                content = yaml.safe_load(uploaded.read())
                imported = content.get("rules", []) if isinstance(content, dict) else []
                if imported:
                    existing = st.session_state.get("custom_rules", [])
                    for r in imported:
                        existing = [x for x in existing if _rule_key(x) != _rule_key(r)]
                        existing.append(r)
                    st.session_state.custom_rules = existing
                    domain_rules = _lib.load_domain_rules(domain)
                    st.session_state.active_rules = _lib.merge_rules(domain_rules, existing)
                    st.success(f"✓ Imported {len(imported)} rules from {uploaded.name}")
                    st.rerun()
                else:
                    st.warning("No rules found in uploaded file. Expected format: `rules: [...]`")
            except Exception as e:
                st.error(f"Failed to parse YAML: {e}")

    # Reset session custom rules
    if custom:
        st.markdown("<br>", unsafe_allow_html=True)
        if st.button("🗑  Clear All Custom Rules", type="secondary"):
            st.session_state.custom_rules = []
            domain_rules = _lib.load_domain_rules(domain)
            st.session_state.active_rules = list(domain_rules)
            st.success("Custom rules cleared. Domain rules still active.")
            st.rerun()


# ── Helpers ──────────────────────────────────────────────────────────────────

def _ensure_session_state():
    if "domain" not in st.session_state:
        st.session_state.domain = "generic"
    if "custom_rules" not in st.session_state:
        st.session_state.custom_rules = []
    if "active_rules" not in st.session_state:
        st.session_state.active_rules = _lib.load_domain_rules("generic")
    if "rule_violations" not in st.session_state:
        st.session_state.rule_violations = []


def _no_rules_hint():
    st.markdown("""
    <div class="stat-card" style="text-align:center;padding:40px">
        <div style="font-size:2.5rem;margin-bottom:12px">📋</div>
        <div style="font-family:'Syne',sans-serif;font-weight:700;color:#c8d6f0;font-size:1rem">
            No active rules yet
        </div>
        <div style="font-family:'DM Mono',monospace;font-size:0.75rem;color:#3d6080;margin-top:8px">
            ← Go to <strong style="color:#00d4ff">Domain Selector</strong> to load industry rules,
            or use <strong style="color:#00d4ff">Add Custom Rule</strong> to define your own.
        </div>
    </div>""", unsafe_allow_html=True)
