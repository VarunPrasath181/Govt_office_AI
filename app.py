import html
from datetime import datetime
from pathlib import Path
import random

import streamlit as st

from backend.audit import (
    AuditEntry,
    append_audit_entry,
    flag_grievance,
    generate_receipt_text,
    load_audit_entries,
)
from backend.digilocker import (
    DEMO_OTP,
    list_demo_citizens,
    request_otp,
    verify_otp_and_fetch,
)
from backend.rules import DOC_LABELS, REQUIRED_DOCS, check_application

AUDIT_LOG_PATH = Path(".audit_log.jsonl")

st.set_page_config(page_title="Scholarship Portal", page_icon="🏛️", layout="centered")

st.markdown("""
<style>
.banner {background:#1F3A93; color:white; padding:18px 24px; border-radius:8px;
         border-bottom:4px solid #F4A300; margin-bottom:20px;}
.banner h2 {margin:0; color:white;}
.banner p {margin:4px 0 0; opacity:.85; font-size:14px;}
.dl-card {background:#EEF4FF; border:1px solid #C5D7FA; border-radius:8px;
          padding:14px 16px; margin-bottom:16px;}
</style>
<div class="banner">
  <h2>🏛️ Scholarship Application Portal</h2>
  <p>DigiLocker-powered autofill &amp; instant automated document verification</p>
</div>
""", unsafe_allow_html=True)


def _init_state() -> None:
    defaults = {
        "dl_challenge": None,
        "dl_docs": [],
        "dl_connected": False,
        "dl_source_label": "Manual",
        "form_name": "",
        "form_age": 20,
        "form_income": 0,
        "form_marks": 70,
        "form_docs": [],
        "last_ref_no": None,
        "last_timestamp": None,
        "last_receipt": None,
        "last_status": None,
        "last_reasons": [],
    }
    for key, val in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = val


_init_state()

tab_apply, tab_audit = st.tabs(["📝 Citizen Application", "📋 Officer Audit & Grievance Log"])

with tab_apply:
    # --- Step 1: DigiLocker Connect & Autofill ---
    st.subheader("1. Connect DigiLocker (Optional Autofill)")
    citizens = list_demo_citizens()
    citizen_options = {
        f"{c['name']} (Aadhaar •••• {c['aadhaar_last4']}) — {c['scenario']}": c["citizen_id"]
        for c in citizens
    }

    if not st.session_state.dl_connected:
        with st.container(border=True):
            mode = st.radio(
                "Choose lookup method",
                ["Quick-select demo citizen", "Enter Aadhaar / Mobile"],
                horizontal=True,
            )
            if mode == "Quick-select demo citizen":
                selected_label = st.selectbox("Demo citizen profile", list(citizen_options.keys()))
                identifier = citizen_options[selected_label]
            else:
                identifier = st.text_input(
                    "12-digit Aadhaar, last 4 digits, or 10-digit mobile",
                    placeholder="e.g. 4821 or 9876543210",
                )

            if st.button("Send DigiLocker OTP"):
                challenge = request_otp(identifier)
                if challenge is None:
                    st.error("No matching citizen profile found in demo DigiLocker.")
                else:
                    st.session_state.dl_challenge = challenge
                    st.info(
                        f"OTP sent to registered mobile {challenge.masked_destination}. "
                        f"(Demo OTP: **{DEMO_OTP}**)"
                    )

            if st.session_state.dl_challenge is not None:
                otp_input = st.text_input("Enter 6-digit OTP", value=DEMO_OTP, max_chars=6)
                consent = st.checkbox(
                    "I consent to share my DigiLocker e-documents for scholarship verification.",
                    value=True,
                )
                if st.button("Verify OTP & Autofill", type="primary"):
                    res = verify_otp_and_fetch(
                        st.session_state.dl_challenge.challenge_id,
                        otp_input,
                        consent,
                    )
                    if not res.success:
                        st.error(res.message)
                    else:
                        payload = res.autofill_payload
                        st.session_state.dl_connected = True
                        st.session_state.dl_docs = res.documents
                        st.session_state.dl_source_label = "DigiLocker"
                        st.session_state.dl_challenge = None
                        st.session_state.form_name = payload["name"]
                        st.session_state.form_age = int(payload["age"])
                        st.session_state.form_income = int(payload["annual_income"])
                        st.session_state.form_marks = int(payload["marks_percent"])
                        st.session_state.form_docs = list(payload["documents"])
                        st.rerun()
    else:
        st.markdown(
            f"<div class='dl-card'>✅ <b>DigiLocker Connected</b> — Autofilled details from "
            f"<b>{len(st.session_state.dl_docs)}</b> verified e-document(s).</div>",
            unsafe_allow_html=True,
        )
        with st.expander("View fetched DigiLocker e-documents"):
            for doc in st.session_state.dl_docs:
                sig = "✅ Signed" if doc.verified_signature else "⚠️ Unverified"
                exp = doc.expiry_date.isoformat() if doc.expiry_date else "No expiry"
                st.write(
                    f"**{DOC_LABELS.get(doc.doc_type, doc.doc_type)}** | "
                    f"Issuer: `{doc.issuer}` | No: `{doc.doc_number}` | "
                    f"Expiry: `{exp}` | {sig}"
                )
        if st.button("Disconnect / Switch Citizen"):
            for key in ("dl_connected", "dl_docs", "dl_challenge"):
                st.session_state[key] = False if key == "dl_connected" else ([] if key == "dl_docs" else None)
            st.session_state.dl_source_label = "Manual"
            st.rerun()

    # --- Step 2: Application Form ---
    st.subheader("2. Application Details")
    col1, col2 = st.columns(2)
    name = col1.text_input("Full name", key="form_name")
    age = col2.number_input("Age", min_value=10, max_value=60, key="form_age")

    col3, col4 = st.columns(2)
    income = col3.number_input("Annual family income (₹)", min_value=0, step=10000, key="form_income")
    marks = col4.slider("Marks (%)", 0, 100, key="form_marks")

    docs = st.multiselect(
        "Documents provided",
        REQUIRED_DOCS,
        format_func=lambda d: DOC_LABELS[d],
        key="form_docs",
    )

    # --- Step 3: Automated Verification ---
    if st.button("Check application", type="primary"):
        if not name.strip():
            st.error("Please enter the applicant's full name.")
            st.stop()

        result = check_application(
            {
                "name": name,
                "age": age,
                "annual_income": income,
                "marks_percent": marks,
                "documents": docs,
            },
            digilocker_docs=st.session_state.dl_docs or None,
        )

        ref_no = f"SCH-{datetime.now().year}-{random.randint(10000, 99999)}"
        timestamp = datetime.now().strftime("%d %b %Y, %I:%M %p")
        receipt = generate_receipt_text(
            ref_no=ref_no,
            timestamp=timestamp,
            applicant_name=name.strip(),
            decision=result,
            source=st.session_state.dl_source_label,
        )

        append_audit_entry(
            AuditEntry(
                ref_no=ref_no,
                timestamp=timestamp,
                applicant_name=name.strip(),
                status=result.status,
                source=st.session_state.dl_source_label,
                reasons=result.reasons,
            ),
            AUDIT_LOG_PATH,
        )

        st.session_state.last_ref_no = ref_no
        st.session_state.last_timestamp = timestamp
        st.session_state.last_receipt = receipt
        st.session_state.last_status = result.status
        st.session_state.last_reasons = result.reasons

        applicant = html.escape(name.strip())
        if result.status == "APPROVED":
            colour, label, icon = "#1E8449", "APPROVED", "✅"
        elif result.status == "REJECTED":
            colour, label, icon = "#C0392B", "REJECTED", "❌"
        else:
            colour, label, icon = "#D68910", "NEEDS MORE INFORMATION", "⚠️"

        st.markdown(f"""
        <div style="background:white; border-left:8px solid {colour}; padding:16px 20px;
                    border-radius:8px; box-shadow:0 1px 4px rgba(0,0,0,.12); margin-top:16px;">
          <div style="font-size:13px; color:#666;">
            Reference No: {ref_no} &nbsp;|&nbsp; {timestamp} &nbsp;|&nbsp; Source: {st.session_state.dl_source_label}
          </div>
          <div style="font-size:22px; font-weight:700; color:{colour}; margin-top:6px;">{icon} {label}</div>
          <div style="font-size:15px; color:#1A1A2E; margin-top:4px;">Applicant: {applicant}</div>
        </div>
        """, unsafe_allow_html=True)

        summary = result.score_summary
        m1, m2, m3 = st.columns(3)
        m1.metric("Documents", f"{summary.get('docs_present', 0)}/{summary.get('docs_total', 3)}")
        cross_total = summary.get("cross_checks_total", 0)
        cross_text = f"{summary.get('cross_checks_passed', 0)}/{cross_total}" if cross_total else "N/A (Manual)"
        m2.metric("Cross-Checks", cross_text)
        rules_text = (
            "Not checked"
            if result.status == "NEEDS_INFO" and summary.get("docs_present", 0) < summary.get("docs_total", 3)
            else f"{summary.get('rules_passed', 0)}/{summary.get('rules_total', 3)}"
        )
        m3.metric("Eligibility Rules", rules_text)

        with st.expander("Why this decision? (Full Verification Breakdown)", expanded=True):
            for chk in result.checks:
                badge = "✅" if chk.passed else "❌"
                st.write(f"{badge} **{chk.name}** — {chk.detail}")

    if st.session_state.last_receipt:
        st.download_button(
            "📄 Download Verification Receipt",
            data=st.session_state.last_receipt,
            file_name=f"{st.session_state.last_ref_no}_receipt.txt",
            mime="text/plain",
        )
        if st.session_state.last_status in ("REJECTED", "NEEDS_INFO"):
            with st.expander("Disagree with the automated check? Request Officer Review"):
                grievance_note = st.text_area(
                    "Explain the issue (e.g., renewed certificate not yet synced)",
                    key="grievance_note_input",
                )
                if st.button("Submit Grievance for Officer Review"):
                    if not grievance_note.strip():
                        st.warning("Please enter a short explanation.")
                    elif flag_grievance(st.session_state.last_ref_no, grievance_note, AUDIT_LOG_PATH):
                        st.success(f"Grievance logged under reference {st.session_state.last_ref_no}.")

with tab_audit:
    st.subheader("Officer Audit & Grievance Log")
    entries = load_audit_entries(AUDIT_LOG_PATH)
    if not entries:
        st.info("No applications checked yet. Run a check in the Citizen Application tab.")
    else:
        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Total Checked", len(entries))
        c2.metric("Approved", sum(1 for e in entries if e.status == "APPROVED"))
        c3.metric("Needs Info", sum(1 for e in entries if e.status == "NEEDS_INFO"))
        c4.metric("Grievances", sum(1 for e in entries if e.grievance_flagged))

        for entry in entries:
            flag_badge = " | 🚩 **Grievance Flagged**" if entry.grievance_flagged else ""
            with st.expander(
                f"{entry.ref_no} — {entry.applicant_name} [{entry.status}] ({entry.source}){flag_badge}"
            ):
                st.caption(f"Checked at: {entry.timestamp}")
                for r in entry.reasons:
                    st.write("•", r)
                if entry.grievance_flagged:
                    st.warning(f"Citizen Grievance Note: {entry.grievance_note}")

st.markdown("---")
st.caption("Demo prototype built for a hackathon. Simulated DigiLocker flow — not an official government system.")
