import os
from datetime import datetime
import html
from pathlib import Path
import random

import streamlit as st
from views.citizen_portal import show_citizen_portal
from views.officer_dashboard import show_officer_dashboard
from backend import extractor as ex
from backend.ai_processor import process_documents_with_ai
from backend.audit import generate_receipt_text
from backend.config import DEFAULT_SYSTEMONE_MODEL, LLMConfig
from backend.languages import SUPPORTED_LANGUAGES, capability_status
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
    save_application_document,
    resubmit_application,
)

STORE_PATH = Path(".applications.jsonl")

st.set_page_config(page_title="Govt Office AI — Multi-Scheme Portal", page_icon=None, layout="wide")

st.markdown("""
<style>
.stApp {background-color: #F4F6FA;}
.block-container {padding-top: 2rem; padding-bottom: 3rem; max-width: 1180px;}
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
        "translator_model": "llama3.2:3b",
        "llm_api_key": "",
        "portal_language": "en",
        "text_size": "Standard",
        "high_contrast": False,
    }
    for key, val in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = val


_init_state()
# Apply redesigned UI theme using existing accessibility settings
from ui.theme import inject_theme

st.session_state["ui_text_scale_label"] = st.session_state["text_size"]
st.session_state["ui_high_contrast"] = st.session_state["high_contrast"]

inject_theme()
# Sidebar: BYOK / System One Configuration
with st.sidebar:
    st.header("AI & RAG Settings (BYOK)")
    provider_options = ["systemone", "gemini", "openai_compatible"]
    current_provider = (
        st.session_state.llm_provider
        if st.session_state.llm_provider in provider_options
        else "systemone"
    )
    st.session_state.llm_provider = st.selectbox(
        "Decision Model Profile",
        provider_options,
        index=provider_options.index(current_provider),
        format_func=lambda p: {
            "systemone": "Local System One (Ollama d1:3b)",
            "gemini": "Cloud BYOK (Gemini)",
            "openai_compatible": "Cloud BYOK (OpenAI / Typesafe Jev)",
        }[p],
        help="Choose local Ollama System One (d1:3b) or a BYOK cloud decision model.",
    )
    model_choices = {
        "systemone": ["d1:3b"],
        "gemini": ["gemini-3.5-flash-lite", "gemini-2.5-pro", "gemini-2.5-flash-lite"],
        "openai_compatible": ["gpt-4o-mini", "gpt-4o", "typesafe-jev-1"],
    }[st.session_state.llm_provider]
    current_model = (
        st.session_state.llm_model
        if st.session_state.llm_model in model_choices
        else model_choices[0]
    )
    st.session_state.llm_model = st.selectbox(
        "Decision Model",
        model_choices,
        index=model_choices.index(current_model),
    )
    st.session_state.llm_api_key = st.text_input(
        "BYOK Cloud API Key (Gemini / OpenAI)",
        value=st.session_state.llm_api_key,
        type="password",
        placeholder="Paste Gemini or OpenAI API key",
        help="Used for Cloud BYOK decisions and Gemini Q&A / Translation.",
    )
    qa_choices = ["llama3.2:3b", "gemini-3.5-flash-lite", "hf.co/LiquidAI/LFM2.5-2.6B-GGUF:Q4_K_M"]
    current_qa = (
        st.session_state.translator_model
        if st.session_state.translator_model in qa_choices
        else qa_choices[0]
    )
    st.session_state.translator_model = st.selectbox(
        "Q&A / Voice / Translator Model",
        qa_choices,
        index=qa_choices.index(current_qa),
        help="Select Gemini (requires BYOK key above) or local Ollama for Q&A, voice, and translation.",
    )
    st.header("Accessibility")
    language_options = {v: k for k, v in SUPPORTED_LANGUAGES.items()}
    language_label = st.selectbox(
        "Interface language",
        list(language_options.keys()),
        index=list(language_options.values()).index(st.session_state.portal_language)
        if st.session_state.portal_language in language_options.values() else 0,
    )
    st.session_state.portal_language = language_options[language_label]
    st.session_state.text_size = st.selectbox(
        "Text size",
        ["Standard", "Large", "Extra large"],
        index=["Standard", "Large", "Extra large"].index(st.session_state.text_size),
    )
    st.session_state.high_contrast = st.toggle(
        "High contrast",
        value=st.session_state.high_contrast,
    )
    st.caption(f"Voice STT: `faster-whisper (local)` / `BYOK Whisper` | Language: `{language_label}`")
    ocr_name = ex.ocr_engine_name()
    st.caption(f"OCR Engine: `{ocr_name or 'pypdf text-only'}`")
    st.caption("RAG Vector Store: `ChromaDB` (auto-indexed from `knowledge/*.md`)")

active_tab = st.segmented_control(
    "Portal",
    ["Citizen Portal", "Officer Portal"],
    key="active_tab",
    label_visibility="collapsed",
    default="Citizen Portal",
)
if active_tab == "Citizen Portal":
    citizen_browse, citizen_track = st.tabs([
        "Browse Services",
        "Track Application",
    ])

    with citizen_browse:
        show_citizen_portal(STORE_PATH)

    with citizen_track:
        st.subheader("Track Application Status & Pre-Check Receipt")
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

                if rec.timeline:
                    st.markdown("**Application timeline**")
                    for event in rec.timeline:
                        st.caption(f"{event.get('timestamp', '')} — **{event.get('event', '')}**: {event.get('details', '')}")

                if rec.citizen_status == "NEEDS_INFO":
                    st.markdown("### Respond to officer request")
                    citizen_notes = st.text_area(
                        "Explanation or correction",
                        key=f"resubmit_notes_{rec.ref_no}",
                        placeholder="Describe the information or document you are providing.",
                )
                    resubmitted_uploads = st.file_uploader(
                        "Upload requested documents",
                        type=["pdf", "png", "jpg", "jpeg", "txt"],
                        accept_multiple_files=True,
                        key=f"resubmit_docs_{rec.ref_no}",
                )
                    resubmit_confirmed = st.checkbox(
                        "I confirm this response includes the requested information.",
                        key=f"resubmit_confirm_{rec.ref_no}",
                )
                    if st.button("Confirm and resubmit", key=f"resubmit_{rec.ref_no}"):
                        if not resubmit_confirmed:
                            st.error("Please confirm the resubmission.")
                        else:
                            refs = [
                                save_application_document(
                                    STORE_PATH,
                                    rec.ref_no,
                                    "clarification",
                                    uploaded.name,
                                    uploaded.getvalue(),
                            )
                                for uploaded in (resubmitted_uploads or [])
                        ]
                            if resubmit_application(
                                rec.ref_no,
                                STORE_PATH,
                                citizen_notes,
                                refs,
                            ):
                                st.success("Response submitted. Your application is back in the officer review queue.")
                                st.rerun()
                            else:
                                st.error("This application could not be resubmitted.")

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

elif active_tab == "Officer Portal":
    show_officer_dashboard(STORE_PATH)



st.markdown("---")
st.caption(
    f"Govt Office AI Prototype · Multi-Scheme (ChromaDB RAG) · "
    f"OCR + {st.session_state.llm_provider} ({st.session_state.llm_model}) Ready"
)
