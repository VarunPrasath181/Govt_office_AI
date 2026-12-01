import os
from datetime import datetime
import html
from pathlib import Path
import random

import streamlit as st

from backend import extractor as ex
from backend.ai_processor import process_documents_with_ai
from backend.audit import generate_receipt_text
from backend.config import DEFAULT_SYSTEMONE_MODEL, LLMConfig
from backend.digilocker import (
    DEMO_OTP,
    list_demo_citizens,
    request_otp,
    verify_otp_and_fetch,
)
from backend.rag import (
    answer_guideline_question,
    list_available_schemes,
    save_uploaded_scheme_md,
)
from backend.rules import DOC_LABELS, REQUIRED_DOCS, Decision, VerificationCheck
from backend.store import (
    ApplicationRecord,
    get_application,
    load_applications,
    record_officer_decision,
    save_application,
)

STORE_PATH = Path(".applications.jsonl")

st.set_page_config(page_title="Govt Office AI — Multi-Scheme Portal", page_icon=None, layout="centered")

st.markdown("""
<style>
.stApp {background-color: #F4F6FA;}
.block-container {padding-top: 2rem; padding-bottom: 3rem; max-width: 820px;}
.banner {
  background: linear-gradient(135deg, #162D59 0%, #23498E 100%);
  color: #FFFFFF;
  padding: 22px 28px;
  border-radius: 10px;
  border-bottom: 4px solid #D97706;
  box-shadow: 0 4px 14px rgba(22, 45, 89, 0.14);
  margin-bottom: 24px;
}
.banner h2 {margin: 0; color: #FFFFFF; font-size: 1.55rem; font-weight: 700; letter-spacing: -0.01em;}
.banner p {margin: 6px 0 0; opacity: 0.9; font-size: 0.92rem; color: #E2E8F0;}
.dl-card {
  background: #EFF6FF;
  border: 1px solid #BFDBFE;
  border-left: 4px solid #1D4ED8;
  border-radius: 8px;
  padding: 12px 16px;
  margin-bottom: 16px;
  color: #1E3A8A;
  font-size: 0.95rem;
}
div[data-testid="stMetric"] {
  background: #FFFFFF;
  border: 1px solid #E2E8F0;
  border-radius: 8px;
  padding: 12px 16px;
  box-shadow: 0 1px 2px rgba(15, 23, 42, 0.04);
}
div[data-testid="stTabs"] button[role="tab"] {
  font-weight: 600;
  padding: 10px 16px;
}
.step-bar {
  display: flex;
  gap: 8px;
  margin-bottom: 20px;
}
.step-pill {
  flex: 1;
  background: #FFFFFF;
  border: 1px solid #E2E8F0;
  border-radius: 6px;
  padding: 8px 10px;
  text-align: center;
  font-size: 0.82rem;
  font-weight: 600;
  color: #334155;
}
.dept-pill {
  display: inline-block;
  background: #E0E7FF;
  color: #1E3A8A;
  padding: 2px 10px;
  border-radius: 999px;
  font-size: 0.78rem;
  font-weight: 600;
  margin-left: 8px;
}
</style>
<div class="banner">
  <h2>Govt Office AI — Multi-Scheme Verification Portal</h2>
  <p>B2G Officer Queue &amp; Citizen Pre-Check · ChromaDB RAG · System One (d1:3b)</p>
</div>
<div class="step-bar">
  <div class="step-pill">1. Select Scheme</div>
  <div class="step-pill">2. Verify Documents</div>
  <div class="step-pill">3. AI Assessment</div>
  <div class="step-pill">4. Officer / Track</div>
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
        "form_raw_notes": "",
        "last_ref_no": None,
        "officer_authenticated": False,
        "officer_id": "",
        "llm_provider": "systemone",
        "llm_model": DEFAULT_SYSTEMONE_MODEL,
        "llm_api_key": "",
    }
    for key, val in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = val


_init_state()

# Sidebar: BYOK / System One Configuration
with st.sidebar:
    st.header("AI & RAG Settings (BYOK)")
    st.session_state.llm_provider = st.selectbox(
        "AI / System One Provider",
        ["systemone", "ollama", "gemini", "openai_compatible", "mock"],
        index=["systemone", "ollama", "gemini", "openai_compatible", "mock"].index(st.session_state.llm_provider),
        help="Uses Ollama System One (d1:3b /v1/systemone) by default. Cloud providers use the BYOK key below.",
    )
    st.session_state.llm_model = st.text_input(
        "Model Name",
        value=st.session_state.llm_model,
        help="e.g. d1:3b, llama3.2:3b, or cloud model ID",
    )
    st.session_state.llm_api_key = st.text_input(
        "BYOK Cloud API Key (Placeholder)",
        value=st.session_state.llm_api_key,
        type="password",
        placeholder="your-api-key-here",
        help="Optional: plug in Typesafe Jev, Gemini, or OpenAI-compatible key.",
    )
    ocr_name = ex.ocr_engine_name()
    st.caption(f"OCR Engine: `{ocr_name or 'pypdf text-only'}`")
    st.caption("RAG Vector Store: `ChromaDB` (auto-indexed from `knowledge/*.md`)")

tab_citizen, tab_officer, tab_track = st.tabs([
    "1–4. Citizen Portal",
    "5–6. Officer Dashboard",
    "7. Track & Receipt",
])

# ==============================================================================
# TAB 1: CITIZEN PORTAL
# ==============================================================================
with tab_citizen:
    st.subheader("Step 1–2: Select Government Scheme")
    schemes = list_available_schemes()
    scheme_names = {v["name"]: k for k, v in schemes.items()}
    chosen_scheme_name = st.selectbox("Available Government Schemes", list(scheme_names.keys()))
    scheme = schemes[scheme_names[chosen_scheme_name]]

    with st.container(border=True):
        st.markdown(
            f"**{scheme['name']}** <span class='dept-pill'>{html.escape(scheme['department'])}</span>",
            unsafe_allow_html=True,
        )
        st.caption(scheme["description"])
        st.markdown(
            "**Required Documents:** "
            + ", ".join(DOC_LABELS.get(d, d) for d in scheme["required_docs"])
        )

    with st.expander("Ask AI About Official Scheme Guidelines (ChromaDB RAG)"):
        rag_q = st.text_input(
            "Ask a question about eligibility, documents, or exceptions",
            placeholder="e.g. What is the maximum annual income?",
        )
        if st.button("Ask Guideline Assistant") and rag_q.strip():
            llm_cfg = LLMConfig(
                provider=st.session_state.llm_provider,
                model=st.session_state.llm_model,
                api_key=st.session_state.llm_api_key,
            )
            rag_ans = answer_guideline_question(rag_q, scheme_id=scheme["id"], config=llm_cfg)
            st.markdown(rag_ans["answer"])
            st.caption("Retrieved Official Sources (ChromaDB):")
            for cite in rag_ans["citations"]:
                st.write(f"• **{cite['section_id']} — {cite['title']}**")

    # Step 3: Autofill via DigiLocker OR OCR
    st.subheader("Step 3: Autofill via DigiLocker or Upload Documents (OCR)")
    input_mode = st.radio(
        "Choose how to provide documents",
        ["DigiLocker Autofill (Simulated)", "Upload PDF / Image Documents (OCR)"],
        horizontal=True,
    )

    if input_mode == "DigiLocker Autofill (Simulated)":
        citizens = list_demo_citizens()
        citizen_options = {
            f"{c['name']} (Aadhaar •••• {c['aadhaar_last4']}) — {c['scenario']}": c["citizen_id"]
            for c in citizens
        }

        if not st.session_state.dl_connected:
            with st.container(border=True):
                mode = st.radio(
                    "Lookup method",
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
                        st.info(f"OTP sent to {challenge.masked_destination}. (Demo OTP: **{DEMO_OTP}**)")

                if st.session_state.dl_challenge is not None:
                    otp_input = st.text_input("Enter 6-digit OTP", value=DEMO_OTP, max_chars=6)
                    consent = st.checkbox(
                        "I consent to share my DigiLocker e-documents for verification.",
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
                f"<div class='dl-card'><b>DigiLocker Connected</b> — Autofilled from "
                f"<b>{len(st.session_state.dl_docs)}</b> verified e-document(s).</div>",
                unsafe_allow_html=True,
            )
            if st.button("Disconnect / Switch Citizen"):
                st.session_state.dl_connected = False
                st.session_state.dl_docs = []
                st.session_state.dl_challenge = None
                st.session_state.dl_source_label = "Manual"
                st.session_state.form_name = ""
                st.session_state.form_age = 20
                st.session_state.form_income = 0
                st.session_state.form_marks = 70
                st.session_state.form_docs = []
                st.session_state.form_raw_notes = ""
                st.rerun()
    else:
        with st.container(border=True):
            st.caption("Upload PDF, PNG, JPG, or TXT files. `backend/extractor.py` runs text extraction or RapidOCR.")
            uploads = {}
            for doc_key in REQUIRED_DOCS:
                uploads[doc_key] = st.file_uploader(
                    DOC_LABELS[doc_key],
                    type=["pdf", "png", "jpg", "jpeg", "txt"],
                    key=f"ocr_up_{doc_key}",
                )
            if st.button("Extract Details from Uploaded Documents (OCR)"):
                extracted_docs = []
                ocr_snippets = []
                for doc_key, uploaded_file in uploads.items():
                    if uploaded_file is None:
                        continue
                    extracted_docs.append(doc_key)
                    res = ex.read_document(uploaded_file)
                    if res.status in (ex.OK, ex.OCR):
                        fields = ex.extract_fields(res.text)
                        st.success(f"{DOC_LABELS[doc_key]}: read via `{res.method}` — extracted {fields}")
                        ocr_snippets.append(f"[{DOC_LABELS[doc_key]}]\n{res.text}")
                        if doc_key == "aadhaar":
                            if "name" in fields:
                                st.session_state.form_name = fields["name"]
                            if "age" in fields:
                                st.session_state.form_age = int(fields["age"])
                        elif doc_key == "income_certificate" and "income" in fields:
                            st.session_state.form_income = int(fields["income"])
                        elif doc_key == "marksheet" and "marks" in fields:
                            st.session_state.form_marks = int(round(fields["marks"]))
                    else:
                        st.warning(f"{DOC_LABELS[doc_key]}: {res.message}")

                if extracted_docs:
                    st.session_state.form_docs = extracted_docs
                    st.session_state.form_raw_notes = "\n\n".join(ocr_snippets)
                    st.session_state.dl_docs = []
                    st.session_state.dl_connected = False
                    st.session_state.dl_source_label = "OCR Upload"

    col1, col2 = st.columns(2)
    name = col1.text_input("Full name", key="form_name")
    age = col2.number_input("Age", min_value=10, max_value=100, key="form_age")

    col3, col4 = st.columns(2)
    income = col3.number_input("Annual family income (₹)", min_value=0, step=10000, key="form_income")
    marks = col4.slider("Marks (%)", 0, 100, key="form_marks")

    docs = st.multiselect(
        "Supporting documents submitted",
        REQUIRED_DOCS,
        format_func=lambda d: DOC_LABELS[d],
        key="form_docs",
    )
    raw_notes = st.text_area(
        "Extracted / Pre-parsed document text (fed to ChromaDB RAG + d1:3b)",
        key="form_raw_notes",
        placeholder="Auto-filled from OCR upload, or paste structured document text...",
        height=80,
    )

    # Step 4: Primary AI Decision (d1:3b System One + ChromaDB RAG)
    if st.button("Submit & Run AI + RAG Check", type="primary"):
        if not name.strip():
            st.error("Please enter the applicant's full name.")
            st.stop()

        form_payload = {
            "name": name.strip(),
            "age": int(age),
            "annual_income": int(income),
            "marks_percent": int(marks),
            "documents": list(docs),
        }

        llm_cfg = LLMConfig(
            provider=st.session_state.llm_provider,
            model=st.session_state.llm_model,
            api_key=st.session_state.llm_api_key,
        )

        with st.spinner("Running ChromaDB RAG + d1:3b System One verification..."):
            ai_result = process_documents_with_ai(
                form_payload,
                digilocker_docs=st.session_state.dl_docs or None,
                raw_doc_notes=raw_notes,
                config=llm_cfg,
                scheme_id=scheme["id"],
            )

        ref_no = f"SCH-{datetime.now().year}-{random.randint(10000, 99999)}"
        submitted_at = datetime.now().strftime("%d %b %Y, %I:%M %p")
        docs_summary = [
            {
                "doc_type": d.doc_type,
                "issuer": d.issuer,
                "doc_number": d.doc_number,
                "expiry_date": d.expiry_date.isoformat() if d.expiry_date else None,
                "verified_signature": d.verified_signature,
            }
            for d in st.session_state.dl_docs
        ]

        record = ApplicationRecord(
            ref_no=ref_no,
            submitted_at=submitted_at,
            scheme_id=scheme["id"],
            scheme_name=scheme["name"],
            applicant_name=name.strip(),
            source=st.session_state.dl_source_label,
            form_data=form_payload,
            digilocker_docs_summary=docs_summary,
            ai_findings=ai_result.to_dict(),
            engine_decision={
                "status": ai_result.recommendation,
                "reasons": ai_result.missing_or_flagged_fields or [ai_result.summary],
                "checks": ai_result.checks,
            },
            citizen_status="PENDING_OFFICER_REVIEW",
        )
        save_application(record, STORE_PATH)
        st.session_state.last_ref_no = ref_no

        st.success(
            f"Application checked & submitted! Reference No: **{ref_no}** — "
            "Sent to **Officer Dashboard** (B2G) and ready for **Pre-Check Receipt** (Track tab)."
        )

        verdict_colors = {
            "APPROVE": "#1E8449",
            "REJECT": "#C0392B",
            "NEEDS_INFO": "#D68910",
        }
        v_color = verdict_colors.get(ai_result.recommendation, "#1D4ED8")
        st.markdown(f"""
        <div style="background:#FFFFFF; border:1px solid #E2E8F0; border-left:6px solid {v_color};
                    border-radius:8px; padding:14px 18px; margin:12px 0;">
          <div style="font-size:0.82rem; color:#64748B;">
            Step 4: Primary AI Decision ({html.escape(ai_result.provider_used)} · {html.escape(ai_result.model_used)})
          </div>
          <div style="font-size:1.25rem; font-weight:700; color:{v_color}; margin-top:4px;">
            {ai_result.recommendation} &nbsp;·&nbsp; {int(ai_result.confidence * 100)}% Confidence
          </div>
          <div style="font-size:0.93rem; color:#1E293B; margin-top:6px;">{html.escape(ai_result.summary)}</div>
        </div>
        """, unsafe_allow_html=True)
        st.progress(min(max(float(ai_result.confidence), 0.0), 1.0))
        if ai_result.checks:
            with st.container(border=True):
                for chk in ai_result.checks:
                    badge = "[PASS]" if chk["passed"] else "[FAIL]"
                    st.write(f"{badge} **{chk['name']}** — {chk['detail']}")

        if ai_result.cited_guidelines:
            with st.expander("Official Guideline References (ChromaDB RAG)", expanded=True):
                for cite in ai_result.cited_guidelines:
                    st.markdown(f"**{cite['section_id']} — {cite['title']}**")
                    st.caption(cite["text"])

# ==============================================================================
# TAB 2: OFFICER DASHBOARD (Authenticated)
# ==============================================================================
with tab_officer:
    st.subheader("Step 5–6: Officer Dashboard & Scheme Admin")
    expected_passcode = os.getenv("OFFICER_PASSCODE", "govt2026")

    if not st.session_state.officer_authenticated:
        with st.container(border=True):
            st.warning("Officer authentication required to view citizen applications or manage schemes.")
            off_id_in = st.text_input("Officer ID", placeholder="e.g. officer", key="login_off_id")
            off_pass_in = st.text_input("Passcode", type="password", placeholder="Demo passcode: govt2026", key="login_off_pass")
            if st.button("Sign In as Officer", type="primary"):
                if off_id_in.strip() and off_pass_in == expected_passcode:
                    st.session_state.officer_authenticated = True
                    st.session_state.officer_id = off_id_in.strip()
                    st.rerun()
                else:
                    st.error("Invalid Officer ID or passcode.")
    else:
        col_hdr, col_out = st.columns([4, 1])
        col_hdr.success(f"Signed in as **{st.session_state.officer_id}**")
        if col_out.button("Logout"):
            st.session_state.officer_authenticated = False
            st.session_state.officer_id = ""
            st.rerun()

        with st.expander("Upload New Scheme Guidelines (.md) — Admin Only"):
            up_md = st.file_uploader("Upload a markdown (.md) scheme guideline file", type=["md"], key="scheme_md_up")
            if up_md is not None and st.button("Add Scheme to ChromaDB RAG"):
                content = up_md.getvalue().decode("utf-8", errors="ignore")
                meta = save_uploaded_scheme_md(up_md.name, content)
                st.success(f"Added scheme **{meta['name']}** (`{meta['id']}`) to `knowledge/` and ChromaDB!")
                st.rerun()

        apps = load_applications(STORE_PATH)
        if not apps:
            st.info("No applications submitted yet. Submit one in the Citizen Portal tab.")
        else:
            c1, c2, c3, c4 = st.columns(4)
            c1.metric("Total", len(apps))
            c2.metric("Pending Review", sum(1 for a in apps if a.citizen_status == "PENDING_OFFICER_REVIEW"))
            c3.metric("Approved", sum(1 for a in apps if a.citizen_status == "APPROVED"))
            c4.metric("Rejected / Info", sum(1 for a in apps if a.citizen_status in ("REJECTED", "NEEDS_INFO")))

            status_filter = st.selectbox(
                "Filter queue",
                ["All", "PENDING_OFFICER_REVIEW", "APPROVED", "REJECTED", "NEEDS_INFO"],
            )
            filtered = apps if status_filter == "All" else [a for a in apps if a.citizen_status == status_filter]

            for rec in filtered:
                with st.expander(
                    f"{rec.ref_no} — {rec.applicant_name} [{rec.citizen_status}] ({rec.source})",
                    expanded=(rec.citizen_status == "PENDING_OFFICER_REVIEW"),
                ):
                    st.caption(f"Submitted: {rec.submitted_at} | Scheme: {rec.scheme_name}")
                    col_left, col_right = st.columns(2)
                    with col_left:
                        st.markdown("**Applicant & Documents**")
                        st.json(rec.form_data)
                        if rec.digilocker_docs_summary:
                            st.markdown("**DigiLocker Verified Docs**")
                            for d in rec.digilocker_docs_summary:
                                st.write(f"• `{d['doc_type']}` ({d['issuer']} — `{d['doc_number']}`)")
                    with col_right:
                        ai = rec.ai_findings
                        st.markdown("**AI + ChromaDB RAG Findings**")
                        st.write(
                            f"Verdict: **{ai.get('recommendation')}** "
                            f"({int(ai.get('confidence', 0) * 100)}% confidence)"
                        )
                        st.write(ai.get("summary", ""))
                        for chk in ai.get("checks", []):
                            badge = "[PASS]" if chk.get("passed") else "[FAIL]"
                            st.write(f"{badge} {chk.get('name')}: {chk.get('detail')}")

                    if rec.ai_findings.get("cited_guidelines"):
                        st.markdown("**Cited Official Guidelines (ChromaDB RAG):**")
                        for cite in rec.ai_findings["cited_guidelines"]:
                            st.caption(f"• **{cite['section_id']} ({cite['title']}):** {cite['text']}")

                    st.divider()
                    st.markdown("**Officer Final Decision**")
                    officer_name = st.text_input(
                        "Officer Name",
                        value=rec.decided_by or "District Nodal Officer",
                        key=f"off_name_{rec.ref_no}",
                    )
                    remarks = st.text_area(
                        "Decision Remarks / Instructions for Citizen",
                        value=rec.officer_remarks or rec.ai_findings.get("citizen_instructions", ""),
                        key=f"off_rem_{rec.ref_no}",
                    )
                    b1, b2, b3 = st.columns(3)
                    if b1.button("Approve", key=f"app_{rec.ref_no}"):
                        record_officer_decision(rec.ref_no, "APPROVED", remarks, officer_name, STORE_PATH)
                        st.rerun()
                    if b2.button("Reject", key=f"rej_{rec.ref_no}"):
                        record_officer_decision(rec.ref_no, "REJECTED", remarks, officer_name, STORE_PATH)
                        st.rerun()
                    if b3.button("Request Info", key=f"inf_{rec.ref_no}"):
                        record_officer_decision(rec.ref_no, "NEEDS_INFO", remarks, officer_name, STORE_PATH)
                        st.rerun()

# ==============================================================================
# TAB 3: TRACK & RECEIPT
# ==============================================================================
with tab_track:
    st.subheader("Step 7: Track Application Status & Pre-Check Receipt")
    apps = load_applications(STORE_PATH)
    default_ref = st.session_state.last_ref_no or (apps[0].ref_no if apps else "")
    lookup_ref = st.text_input("Enter Reference Number", value=default_ref, placeholder="e.g. SCH-2026-12345")

    if lookup_ref.strip():
        rec = get_application(lookup_ref, STORE_PATH)
        if rec is None:
            st.warning("No application found with that Reference Number.")
        else:
            status_map = {
                "PENDING_OFFICER_REVIEW": ("#2E86C1", "PENDING OFFICER REVIEW", "PENDING"),
                "APPROVED": ("#1E8449", "APPROVED", "APPROVED"),
                "REJECTED": ("#C0392B", "REJECTED", "REJECTED"),
                "NEEDS_INFO": ("#D68910", "NEEDS ADDITIONAL INFORMATION", "ACTION REQUIRED"),
            }
            colour, label, icon = status_map.get(rec.citizen_status, ("#555", rec.citizen_status, "ℹ️"))
            applicant_safe = html.escape(rec.applicant_name)
            st.markdown(f"""
            <div style="background:white; border-left:8px solid {colour}; padding:16px 20px;
                        border-radius:8px; box-shadow:0 1px 4px rgba(0,0,0,.12); margin-top:12px;">
              <div style="font-size:13px; color:#666;">
                Reference No: {rec.ref_no} &nbsp;|&nbsp; Scheme: {html.escape(rec.scheme_name)} &nbsp;|&nbsp; {rec.submitted_at}
              </div>
              <div style="font-size:22px; font-weight:700; color:{colour}; margin-top:6px;">{label}</div>
              <div style="font-size:15px; color:#1A1A2E; margin-top:4px;">Applicant: {applicant_safe}</div>
            </div>
            """, unsafe_allow_html=True)

            if rec.officer_remarks:
                st.info(f"**Officer Instructions ({rec.decided_by or 'Officer'}):** {rec.officer_remarks}")
            else:
                st.info(f"**AI Pre-Check Guidance:** {rec.ai_findings.get('citizen_instructions', '')}")

            checks = [VerificationCheck(**c) for c in rec.engine_decision.get("checks", [])]
            stored_decision = Decision(
                status=rec.citizen_status,
                reasons=rec.engine_decision.get("reasons", []),
                checks=checks,
            )
            receipt_txt = generate_receipt_text(
                ref_no=rec.ref_no,
                timestamp=rec.decided_at or rec.submitted_at,
                applicant_name=rec.applicant_name,
                decision=stored_decision,
                source=rec.source,
            )
            st.download_button(
                "Download Status Receipt",
                data=receipt_txt,
                file_name=f"{rec.ref_no}_status_receipt.txt",
                mime="text/plain",
            )

st.markdown("---")
st.caption(
    f"Govt Office AI Prototype · Multi-Scheme (ChromaDB RAG) · "
    f"OCR + {st.session_state.llm_provider} ({st.session_state.llm_model}) Ready"
)
