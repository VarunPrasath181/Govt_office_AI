import html
import hashlib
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
from backend.rag import answer_guideline_question
from backend.languages import translate_text
from backend.voice import transcribe_audio
from backend.voice_assistant import handle_voice_command
from backend.schemes import DOCS, DOMAINS, SCHEMES, search_schemes
from backend.store import (
    ApplicationRecord,
    find_duplicate_application,
    save_application,
    save_application_document,
)
from ui.components import render_scheme_catalogue, normalize_scheme, render_hero

def _queue_prefill(session_state, scheme_id: str, values: dict) -> None:
    key = f"pending_prefill_{scheme_id}"
    pending = dict(session_state.get(key, {}))
    pending.update(values)
    session_state[key] = pending


def _apply_pending_prefill(session_state, scheme_id: str) -> None:
    """Apply queued values before their corresponding Streamlit widgets are created."""
    pending_key = f"pending_prefill_{scheme_id}"
    pending = session_state.get(pending_key, {})
    for field, value in pending.items():
        widget_key = f"name_{scheme_id}" if field == "name" else f"{scheme_id}_{field}"
        session_state[widget_key] = value
    if pending_key in session_state:
        del session_state[pending_key]


def _scheme_result_card(scheme_id: str, scheme: dict) -> None:
    domain = DOMAINS.get(scheme["domain"], {})
    with st.container(border=True):
        st.markdown(
            f"### {domain.get('icon', '🏛️')} {html.escape(scheme['title'])}",
            unsafe_allow_html=True,
        )
        st.caption(f"{domain.get('title', scheme['domain'])} · {scheme.get('status', 'Demonstration catalogue')}")
        st.write(scheme["summary"])
        st.markdown(f"**Potential benefit:** {html.escape(str(scheme.get('benefit', 'See official guidance')))}")
        if st.button("View and apply", key=f"select_{scheme_id}"):
            st.session_state.selected_scheme_id = scheme_id
            st.session_state.citizen_portal_page = "application"
            st.rerun()


def _qa_llm_config() -> LLMConfig:
    """Use Gemini/Cloud for Q&A & Voice when selected or API key is set; else local Ollama."""
    t_model = st.session_state.get("translator_model", "llama3.2:3b")
    api_key = st.session_state.get("llm_api_key", "")
    if "gemini" in t_model.lower() and api_key and api_key != "your-api-key-here":
        return LLMConfig(provider="gemini", model=t_model, api_key=api_key)
    if st.session_state.get("llm_provider") in ("gemini", "openai_compatible") and api_key:
        return LLMConfig(
            provider=st.session_state.llm_provider,
            model=st.session_state.llm_model,
            api_key=api_key,
        )
    return LLMConfig(provider="ollama", model=t_model, api_key=api_key)


def show_citizen_portal(store_path):
    with st.container(border=True):
        st.markdown("**Voice Assistant (Whisper STT + RAG)**")
        st.caption("Speak in English, Hindi, or Tamil to ask scheme rules, switch language, or autofill details.")
        top_audio = st.audio_input("Tap microphone to speak", key="voice_in_global")
        if top_audio is not None and st.button("Transcribe & Ask / Assist", key="voice_btn_global", type="primary"):
            qa_cfg = _qa_llm_config()
            active_scheme = st.session_state.get("selected_scheme_id", "merit-scholarship")
            with st.spinner("Transcribing with Whisper..."):
                tr = transcribe_audio(
                    top_audio.getvalue(),
                    language_hint=st.session_state.get("portal_language", "en"),
                    config=qa_cfg,
                )
            if tr["error"] or not tr["text"]:
                st.warning(tr["error"] or "Could not hear speech. Please try again.")
            else:
                st.info(f"**Transcript ({tr['language']}, {tr['provider']}):** {tr['text']}")
                res = handle_voice_command(
                    tr["text"],
                    tr["language"],
                    st.session_state.get("portal_language", "en"),
                    active_scheme,
                    config=qa_cfg,
                    translator_model=qa_cfg.model,
                )
                if res["switch_language"]:
                    st.session_state.portal_language = res["switch_language"]
                if res["fill_fields"]:
                    mapped = dict(res["fill_fields"])
                    if "annual_income" in mapped:
                        mapped["income"] = mapped.pop("annual_income")
                    if "marks_percent" in mapped:
                        mapped["marks"] = mapped.pop("marks_percent")
                    _queue_prefill(st.session_state, active_scheme, mapped)
                st.success(res["reply_localized"])
                if res["fill_fields"] or res["switch_language"]:
                    st.rerun()

    if st.session_state.get("citizen_portal_page", "catalogue") != "application":
        search = render_hero(search_key="citizen_scheme_search")

        results = search_schemes(search)

        if not results:
            st.info("No catalogue match found. Try a broader service or need.")
            return

        # Keep the original scheme IDs while adapting data for the new cards.
        scheme_items = []
        for scheme_id, scheme, _score in results:
            item = dict(scheme)
            item["id"] = scheme_id
            item["category"] = DOMAINS.get(scheme["domain"], {}).get(
                "title", scheme["domain"]
            )
            scheme_items.append(item)

        action, chosen_id = render_scheme_catalogue(
            scheme_items,
            key="citizen_catalogue",
        )

        if action and chosen_id:
            st.session_state.selected_scheme_id = chosen_id
            st.session_state.citizen_portal_page = "application"
            st.rerun()

        return

    selected_id = st.session_state.get("selected_scheme_id", "merit-scholarship")
    scheme = SCHEMES[selected_id]
    if st.button("← Back to schemes", key="back_to_scheme_catalogue"):
        st.session_state.citizen_portal_page = "catalogue"
        st.rerun()

    with st.container():
        st.subheader(scheme["title"])
        st.caption(
            f"{DOMAINS.get(scheme['domain'], {}).get('title', scheme['domain'])} "
            "· Demonstration catalogue entry; confirm all rules with the issuing authority."
        )
        st.write(scheme["summary"])
        st.markdown(f"**Potential benefit:** {scheme.get('benefit', 'Refer to official guidance')}")
        st.markdown(f"**Required documents:** {', '.join(DOCS[doc]['label'] for doc in scheme['docs'])}")
        st.markdown("**Eligibility checks**")
        for rule in scheme.get("rules", []):
            st.write(f"- {rule['msg']}")

        if scheme.get("govt_action"):
            with st.expander("Programme overview"):
                st.write(scheme["govt_action"])

        with st.expander("Voice & Multilingual Assistant (Whisper + RAG)"):
            st.caption("Speak in English, Hindi, or Tamil to ask rules, switch language, or autofill form fields.")
            audio_val = st.audio_input("Record voice command", key=f"voice_in_{selected_id}")
            if audio_val is not None and st.button("Transcribe & Assist", key=f"voice_btn_{selected_id}"):
                cfg = LLMConfig(
                    provider=st.session_state.llm_provider,
                    model=st.session_state.llm_model,
                    api_key=st.session_state.llm_api_key,
                )
                t_model = st.session_state.get("translator_model", "llama3.2:3b")
                with st.spinner("Transcribing with Whisper and processing..."):
                    tr = transcribe_audio(
                        audio_val.getvalue(),
                        language_hint=st.session_state.get("portal_language", "en"),
                        config=cfg,
                    )
                if tr["error"] or not tr["text"]:
                    st.warning(tr["error"] or "Could not hear speech. Please try again.")
                else:
                    st.info(f"**Transcript ({tr['language']}, {tr['provider']}):** {tr['text']}")
                    res = handle_voice_command(
                        tr["text"],
                        tr["language"],
                        st.session_state.get("portal_language", "en"),
                        selected_id,
                        config=cfg,
                        translator_model=t_model,
                    )
                    if res["switch_language"]:
                        st.session_state.portal_language = res["switch_language"]
                    if res["fill_fields"]:
                        mapped = dict(res["fill_fields"])
                        if "annual_income" in mapped:
                            mapped["income"] = mapped.pop("annual_income")
                        if "marks_percent" in mapped:
                            mapped["marks"] = mapped.pop("marks_percent")
                        _queue_prefill(st.session_state, selected_id, mapped)
                    st.success(res["reply_localized"])
                    if res["fill_fields"] or res["switch_language"]:
                        st.rerun()

        rag_q = st.text_input(
            "Ask about eligibility or documents",
            key=f"rag_{selected_id}",
            placeholder="e.g. What documents are required?",
        )
        if st.button("Ask official-guideline assistant", key=f"ask_guidelines_{selected_id}") and rag_q.strip():
            cfg = _qa_llm_config()
            p_lang = st.session_state.get("portal_language", "en")
            q_en = translate_text(rag_q, "en", source_lang=p_lang, config=cfg, translator_model=cfg.model) if p_lang != "en" else rag_q
            rag_answer = answer_guideline_question(q_en, scheme_id=selected_id, config=cfg)
            ans_text = translate_text(rag_answer["answer"], p_lang, source_lang="en", config=cfg, translator_model=cfg.model) if p_lang != "en" else rag_answer["answer"]
            st.markdown(ans_text)
            for citation in rag_answer["citations"]:
                st.caption(
                    f"{citation['source']} · {citation['section_id']} — {citation['title']} "
                    f"· {citation['source_status']}"
                )

    with st.container():
        _apply_pending_prefill(st.session_state, selected_id)
        st.caption(f"Applying for: {scheme['title']}")
        name = st.text_input("Full name", key=f"name_{selected_id}")
        form_data = {"name": name.strip()}

        for field in scheme["fields"]:
            key = f"{selected_id}_{field['key']}"
            if field["type"] == "number":
                form_data[field["key"]] = st.number_input(
                    field["label"],
                    min_value=field["min"],
                    max_value=field["max"],
                    value=field["default"],
                    step=field["step"],
                    key=key,
                )
            elif field["type"] == "select":
                form_data[field["key"]] = st.selectbox(field["label"], field["options"], key=key)

        st.markdown("**Required documents**")
        uploaded_docs: list[str] = []
        pending_document_uploads: list[tuple[str, str, bytes]] = []
        extracted_notes: list[str] = []
        prefill_queued = False
        for doc_key in scheme["docs"]:
            label = DOCS[doc_key]["label"]
            uploaded = st.file_uploader(
                label,
                type=["pdf", "png", "jpg", "jpeg", "txt"],
                key=f"doc_{selected_id}_{doc_key}",
            )
            if uploaded is not None:
                uploaded_docs.append(doc_key)
                pending_document_uploads.append((doc_key, uploaded.name, uploaded.getvalue()))
                result = ex.read_document(uploaded)
                if result.status in (ex.OK, ex.OCR):
                    extracted_notes.append(f"[{label}]\n{result.text}")
                    fields = ex.extract_fields(result.text)
                    processed_key = f"processed_prefills_{selected_id}"
                    processed_uploads = st.session_state.setdefault(processed_key, set())
                    upload_fingerprint = hashlib.sha256(uploaded.getvalue()).hexdigest()
                    if upload_fingerprint not in processed_uploads:
                        prefill_values = {}
                        processed_uploads.add(upload_fingerprint)
                        if doc_key == "aadhaar":
                            if fields.get("name"):
                                form_data["name"] = fields["name"]
                                prefill_values["name"] = fields["name"]
                            if fields.get("age"):
                                prefill_values["age"] = int(fields["age"])
                        elif doc_key == "income_certificate" and fields.get("income") is not None:
                            prefill_values["income"] = int(fields["income"])
                        if prefill_values:
                            _queue_prefill(st.session_state, selected_id, prefill_values)
                            prefill_queued = True
                else:
                    st.warning(f"{label}: {result.message}")

        if prefill_queued:
            st.rerun()

        if st.checkbox("Use DigiLocker demonstration autofill", key=f"dl_{selected_id}", value=False):
            uploaded_docs.extend(
                doc
                for doc in st.session_state.get(f"demo_docs_{selected_id}", [])
                if doc not in uploaded_docs
            )
            citizens = list_demo_citizens()
            citizen_label = st.selectbox(
                "Demo citizen",
                [f"{citizen['name']} — {citizen['scenario']}" for citizen in citizens],
            )
            citizen_id = next(
                citizen["citizen_id"]
                for citizen in citizens
                if f"{citizen['name']} — {citizen['scenario']}" == citizen_label
            )
            consent = st.checkbox("I consent to use these demonstration documents", value=True)
            if st.button("Verify demo DigiLocker OTP", key=f"verify_demo_{selected_id}"):
                challenge = request_otp(citizen_id)
                if challenge:
                    result = verify_otp_and_fetch(
                        challenge.challenge_id,
                        DEMO_OTP,
                        consent_given=consent,
                    )
                    if result.success:
                        payload = result.autofill_payload
                        _queue_prefill(st.session_state, selected_id, {
                            "name": payload["name"],
                            "age": int(payload["age"]),
                            "income": int(payload["annual_income"]),
                            "marks": int(payload["marks_percent"]),
                        })
                        st.session_state[f"demo_docs_{selected_id}"] = [
                            doc.doc_type for doc in result.documents
                        ]
                        st.success("Demonstration DigiLocker documents connected.")
                        st.rerun()
                    else:
                        st.error(result.message)

        raw_notes = st.text_area(
            "Additional document text",
            value="\n\n".join(extracted_notes),
            height=80,
            key=f"notes_{selected_id}",
        )
        confirmed_submission = st.checkbox(
            "I confirm that the information above is correct and I consent to officer review.",
            key=f"confirm_submit_{selected_id}",
        )

        if st.button("Submit for pre-check", type="primary", key=f"submit_{selected_id}"):
            if not form_data["name"]:
                st.error("Please enter the applicant's full name.")
                st.stop()
            if not confirmed_submission:
                st.error("Please confirm the application details before submitting.")
                st.stop()

            normalized = dict(form_data)
            normalized["annual_income"] = int(normalized.get("income", 0))
            normalized["marks_percent"] = int(normalized.get("marks", 0))
            normalized["documents"] = uploaded_docs

            duplicate = find_duplicate_application(
                form_data["name"],
                selected_id,
                normalized,
                store_path,
            )
            if duplicate:
                st.warning(
                    f"An open application already exists with reference **{duplicate.ref_no}**."
                )
                st.stop()

            cfg = LLMConfig(
                provider=st.session_state.llm_provider,
                model=st.session_state.llm_model,
                api_key=st.session_state.llm_api_key,
            )
            with st.spinner("Running eligibility, document, and guideline checks..."):
                ai_result = process_documents_with_ai(
                    normalized,
                    raw_doc_notes=raw_notes,
                    config=cfg,
                    scheme_id=selected_id,
                )

            ref_no = f"{scheme['code']}-{datetime.now().year}-{random.randint(10000, 99999)}"
            submitted_at = datetime.now().strftime("%d %b %Y, %I:%M %p")
            document_refs = [
                save_application_document(
                    store_path,
                    ref_no,
                    document_key,
                    original_filename,
                    data,
                )
                for document_key, original_filename, data in pending_document_uploads
            ]
            record = ApplicationRecord(
                ref_no=ref_no,
                submitted_at=submitted_at,
                scheme_id=selected_id,
                scheme_name=scheme["title"],
                applicant_name=form_data["name"],
                source="OCR / Manual",
                form_data=normalized,
                digilocker_docs_summary=[],
                ai_findings=ai_result.to_dict(),
                engine_decision={
                    "status": ai_result.recommendation,
                    "reasons": ai_result.missing_or_flagged_fields or [ai_result.summary],
                    "checks": ai_result.checks,
                },
                citizen_status="PENDING_OFFICER_REVIEW",
                document_refs=document_refs,
                guideline_version="demonstration-catalogue-v1",
            )
            save_application(record, store_path)
            st.session_state.last_ref_no = ref_no
            st.success(
                f"Application submitted for officer review. Reference number: **{ref_no}**"
            )
            st.info(ai_result.summary)
