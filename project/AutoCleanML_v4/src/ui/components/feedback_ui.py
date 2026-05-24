"""feedback_ui.py - Feedback collection UI"""
import streamlit as st
import json
from pathlib import Path
from datetime import datetime

ALTERNATIVES = {
    "Imputation":          ["mean", "median", "mode", "drop_row", "forward_fill", "knn"],
    "OutlierCapping":      ["remove_row", "log_transform", "leave_as_is", "zscore_cap"],
    "DomainViolation":     ["remove_row", "leave_as_is"],
    "OneHotEncoding":      ["label_encoding", "frequency_encoding", "binary_encoding"],
    "LabelEncoding":       ["one_hot", "frequency_encoding"],
    "DropHighMissingCols": ["impute_anyway", "leave_and_flag"],
    "Deduplication":       ["keep_last", "keep_all"],
}


def render_feedback():
    st.header("💬 Feedback & Learning")
    st.markdown(
        "Review the operations AutoCleanML performed. "
        "Your corrections are stored locally and improve future runs."
    )

    ops = st.session_state.get("operation_log", [])
    if not ops:
        st.info("Run the cleaning pipeline first to see operations.")
        return

    ROOT = Path(__file__).parent.parent.parent.parent
    fb_dir = ROOT / "data" / "feedback"
    fb_dir.mkdir(parents=True, exist_ok=True)

    feedback_items = []
    st.info(f"**{len(ops)} operations** to review. Mark each as correct or suggest an alternative.")

    for i, op in enumerate(ops):
        with st.expander(f"[{i+1:02d}] {op['operation']} — {op['column']}", expanded=False):
            st.write(f"**Action:** {op['action']}")
            st.write(f"**Method:** {op.get('method', 'N/A')}")
            if op.get("rows_affected", 0) > 0:
                st.write(f"**Rows affected:** {op['rows_affected']}")

            rating = st.radio(
                "Was this correct?",
                ["✅ Correct", "❌ Wrong"],
                key=f"fb_{i}",
                horizontal=True
            )

            correction = None
            if "Wrong" in rating:
                alts = ALTERNATIVES.get(op["operation"], [])
                if alts:
                    correction = st.selectbox(
                        "Better approach:",
                        ["(select one)"] + alts + ["Custom..."],
                        key=f"alt_{i}"
                    )
                    if correction == "Custom...":
                        correction = st.text_input("Describe the correct approach:", key=f"custom_{i}")
                    elif correction == "(select one)":
                        correction = None
                else:
                    correction = st.text_input("Describe the correct approach:", key=f"custom_{i}")

            feedback_items.append({
                "operation": op["operation"],
                "column": op["column"],
                "method_used": op.get("method"),
                "rating": "correct" if "Correct" in rating else "wrong",
                "correction": correction,
            })

    if st.button("💾 Submit Feedback", type="primary", use_container_width=True):
        session = {
            "timestamp": datetime.now().isoformat(),
            "feedback": feedback_items
        }
        fname = fb_dir / f"feedback_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        with open(fname, "w") as f:
            json.dump(session, f, indent=2)

        n_wrong = sum(1 for fb in feedback_items if fb["rating"] == "wrong")
        n_correct = sum(1 for fb in feedback_items if fb["rating"] == "correct")
        st.success(
            f"✅ Feedback saved! {n_correct} correct, {n_wrong} corrections. "
            f"Knowledge base will improve on next run."
        )
