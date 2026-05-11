#ui/ui.py
import streamlit as st
import json
import os
from app.engine import check_compliance

# Page configuration
st.set_page_config(page_title="SAP Firefighter Reviewer", page_icon="🔥", layout="wide")

st.title("🔥 SAP Firefighter Log Compliance Reviewer")
st.markdown("Upload a JSON file containing session logs to perform an automated audit based on rules and AI.")

# File upload
uploaded_file = st.file_uploader("Choose session file (JSON)", type=["json"])

if uploaded_file is not None:
    try:
        # Read data from file
        session_data = json.load(uploaded_file)
        session_id = session_data.get("session_id", "Brak ID")
        
        st.info(f"Session loaded: **{session_id}** (User: {session_data.get('firefighter_user', 'Unkown')})")

        if st.button("🚀 Analyze", type="primary"):
            with st.spinner("Analyzing logs..."):
                
                # Launching main function from engine.py
                verdict_obj = check_compliance(session_data)

                st.markdown("---")
                st.header("📊 Result")

                # Results coloring
                color_map = {
                    "PASS": "green",
                    "REJECT": "red",
                    "NEEDS_CORRECTION": "orange"
                }
                v_color = color_map.get(verdict_obj.verdict, "gray")
                st.markdown(f"### The final verdict: <span style='color:{v_color}'>{verdict_obj.verdict}</span>", unsafe_allow_html=True)

                # Findings
                if verdict_obj.findings:
                    st.subheader(f"🚩 Detected violations ({len(verdict_obj.findings)})")
                    for f in verdict_obj.findings:
                        with st.expander(f"{f.rule_id} | 🔴 Severity: {f.severity.upper()} | {f.description}"):
                            st.write(f"**Location in the log:** `{f.location}`")
                            st.write(f"**Evidence:** {f.evidence}")
                else:
                    st.success("✅ No violations. The session appears to be fully in line with the policy.")

                # AI Suggested Corrections
                if verdict_obj.suggested_correction:
                    st.subheader("🤖 Communication suggestion from AI")
                    st.info(f"**Message to the user:**\n\n{verdict_obj.suggested_correction.message_to_firefighter}")
                    
                    if verdict_obj.suggested_correction.suggested_reason_rewrite:
                        st.success(f"**Reason rewrite:**\n\n{verdict_obj.suggested_correction.suggested_reason_rewrite}")

        # Human decision section
        st.markdown("---")
        st.subheader("👨‍⚖️ The auditor's decision")
        st.write("As an auditor, review the results above and make a final decision:")
        
        col1, col2, col3 = st.columns(3)
        
        def save_human_decision(decision):
            os.makedirs("output", exist_ok=True)
            with open("output/human_decisions.jsonl", "a", encoding="utf-8") as f:
                record = {"session_id": session_id, "human_decision": decision}
                f.write(json.dumps(record) + "\n")
            st.toast(f"Zapisano decyzję: {decision}!", icon="💾")

        with col1:
            if st.button("✅ PASS", use_container_width=True):
                save_human_decision("PASS")
        with col2:
            if st.button("⚠️ SEND-BACK", use_container_width=True):
                save_human_decision("NEEDS_CORRECTION")
        with col3:
            if st.button("❌ REJECT", use_container_width=True):
                save_human_decision("REJECT")

    except Exception as e:
        st.error(f"An error occurred while analyzing the file: {e}")