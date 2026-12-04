import html
import random
from datetime import datetime

import streamlit as st

from backend import extractor as ex
from backend.ai_processor import process_documents_with_ai
from backend.config import LLMConfig
from backend.digilocker import (
    DEMO_OTP,
    list_demo_citizens,
    request_otp,
    verify_otp_and_fetch,
)
from backend.rag import answer_guideline_question, list_available_schemes
from backend.rules import DOC_LABELS, REQUIRED_DOCS
from backend.store import ApplicationRecord, save_application

# ==============================================================================
# TAB 1: CITIZEN PORTAL
# ==============================================================================
def show_citizen_portal(store_path):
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
        save_application(record, store_path)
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
