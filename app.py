import html
import random
from datetime import datetime

import streamlit as st
from backend.rules import check_application, REQUIRED_DOCS, DOC_LABELS

st.set_page_config(page_title="Scholarship Portal", page_icon="🏛️", layout="centered")

st.markdown("""
<style>
.banner {background:#1F3A93; color:white; padding:18px 24px; border-radius:8px;
         border-bottom:4px solid #F4A300; margin-bottom:24px;}
.banner h2 {margin:0; color:white;}
.banner p {margin:4px 0 0; opacity:.85; font-size:14px;}
</style>
<div class="banner">
  <h2>🏛️ Scholarship Application Portal</h2>
  <p>Instant eligibility verification</p>
</div>
""", unsafe_allow_html=True)

# Row 1: name and age side by side
col1, col2 = st.columns(2)
name = col1.text_input("Full name")
age = col2.number_input("Age", min_value=10, max_value=60, value=20)

# Row 2: income and marks side by side
col3, col4 = st.columns(2)
income = col3.number_input("Annual family income (₹)", min_value=0, step=10000)
marks = col4.slider("Marks (%)", 0, 100, 70)

# Documents with friendly names
docs = st.multiselect(
    "Documents uploaded",
    REQUIRED_DOCS,
    format_func=lambda d: DOC_LABELS[d],
)

if st.button("Check application"):
    result = check_application({
        "age": age,
        "annual_income": income,
        "marks_percent": marks,
        "documents": docs,
    })
    if not name.strip():
        st.error("Please enter the applicant's full name.")
        st.stop()

    # Reference number and time for the result card
    ref_no = f"SCH-{datetime.now().year}-{random.randint(10000, 99999)}"
    timestamp = datetime.now().strftime("%d %b %Y, %I:%M %p")
    applicant = html.escape(name) if name else "Name not provided"

    # Pick colour and label for the status
    if result.status == "APPROVED":
        colour, label, icon = "#1E8449", "APPROVED", "✅"
    elif result.status == "REJECTED":
        colour, label, icon = "#C0392B", "REJECTED", "❌"
    else:
        colour, label, icon = "#D68910", "NEEDS MORE INFORMATION", "⚠️"

    # Status card
    st.markdown(f"""
    <div style="background:white; border-left:8px solid {colour}; padding:16px 20px;
                border-radius:8px; box-shadow:0 1px 4px rgba(0,0,0,.12); margin-top:16px;">
      <div style="font-size:13px; color:#666;">Reference No: {ref_no} &nbsp;|&nbsp; {timestamp}</div>
      <div style="font-size:22px; font-weight:700; color:{colour}; margin-top:6px;">{icon} {label}</div>
      <div style="font-size:15px; color:#1A1A2E; margin-top:4px;">Applicant: {applicant}</div>
    </div>
    """, unsafe_allow_html=True)

    # Summary boxes
    total_rules = 3
    if result.status == "NEEDS_INFO":
        rules_text = "Not checked yet"
    elif result.status == "REJECTED":
        rules_text = f"{total_rules - len(result.reasons)}/{total_rules}"
    else:
        rules_text = f"{total_rules}/{total_rules}"

    m1, m2 = st.columns(2)
    m1.metric("Documents provided", f"{len(docs)}/{len(REQUIRED_DOCS)}")
    m2.metric("Rules passed", rules_text)

    # Explanation
    with st.expander("Why this decision?", expanded=True):
        for r in result.reasons:
            st.write("•", r)

# Footer
st.markdown("---")
st.caption("Demo prototype built for a hackathon. Not an official government system.")