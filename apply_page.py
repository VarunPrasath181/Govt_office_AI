import html
import random
from datetime import datetime

import streamlit as st

import ui
from backend.engine import evaluate
from backend import extractor as ex
from backend.schemes import DOCS, DOMAINS, SCHEMES

STYLE = {
    "APPROVED": ("#1E8449", "APPROVED", "✅"),
    "REJECTED": ("#C0392B", "REJECTED", "❌"),
    "NEEDS_INFO": ("#D68910", "NEEDS MORE INFORMATION", "⚠️"),
}


def show_apply(scheme_id):
    scheme = SCHEMES[scheme_id]
    sid = scheme_id

    st.button(f"← Back to {DOMAINS[scheme['domain']]['title']}", on_click=ui.go,
              args=("domain",), kwargs={"domain": scheme["domain"]})
    st.subheader(scheme["title"])
    st.caption(f"{scheme['summary']}  ·  Benefit: {scheme['benefit']}")

    # ---------- 1. Upload documents ----------
    st.markdown("#### 1. Upload your documents")
    st.caption("Details are read from your documents automatically. You can correct them in step 2.")

    uploads = {}
    for d in scheme["docs"]:
        types = ["pdf", "txt"] if DOCS[d]["provides"] else ["pdf", "txt", "png", "jpg", "jpeg"]
        uploads[d] = st.file_uploader(DOCS[d]["label"], type=types, key=f"{sid}_up_{d}")
    uploaded_docs = [d for d, f in uploads.items() if f is not None]

    # Read details from the documents that can provide them
    
    # Read details from uploaded documents using the enhanced extractor
    extracted = {}

    for d, f in uploads.items():
        if f is None or not DOCS[d]["provides"]:
            continue

        result = ex.read_document(f)

        if result.status not in (ex.OK, ex.OCR):
            st.warning(
                f"{DOCS[d]['label']}: {result.message}. "
                "Please enter the details manually."
            )
            continue

        found = ex.extract_fields(result.text, d)

        for key in DOCS[d]["provides"]:
            if key in found:
                extracted[key] = found[key]

        if result.status == ex.OCR:
            st.info(
                f"📷 {DOCS[d]['label']} was read using OCR. "
                "Please verify the extracted details."
            )


    labels = {"name": "Name"} | {f["key"]: f["label"] for f in scheme["fields"]}
    extracted = {k: v for k, v in extracted.items() if k in labels}
    if extracted:
        with st.expander("📄 Details read from your documents", expanded=True):
            for key, value in extracted.items():
                st.write(f"• **{labels[key]}:** {value}")

    # ---------- 2. Confirm details ----------
    st.markdown("#### 2. Confirm your details")
    # Widget keys change when extracted values change, so the boxes refill on new uploads
    version = "-".join(f"{k}={extracted[k]}" for k in sorted(extracted))

    name = st.text_input("Full name", value=extracted.get("name", ""), key=f"{sid}_name_{version}")

    values = {}
    cols = st.columns(2)
    for i, f in enumerate(scheme["fields"]):
        col = cols[i % 2]
        key = f"{sid}_{f['key']}_{version}"
        if f["type"] == "number":
            kind = type(f["default"])
            start = kind(max(f["min"], min(f["max"], extracted.get(f["key"], f["default"]))))
            values[f["key"]] = col.number_input(f["label"], min_value=f["min"], max_value=f["max"],
                                                value=start, step=f["step"], key=key)
        else:
            values[f["key"]] = col.selectbox(f["label"], f["options"], key=key)

    # ---------- 3. Decision ----------
    if st.button("Check application", type="primary", key=f"{sid}_check"):
        if not name.strip():
            st.error("Please enter the applicant's full name.")
        else:
            _show_result(scheme, name, evaluate(scheme, values, uploaded_docs), uploaded_docs)


def _show_result(scheme, name, decision, uploaded_docs):
    colour, label, icon = STYLE[decision.status]
    ref_no = f"{scheme['code']}-{datetime.now().year}-{random.randint(10000, 99999)}"
    timestamp = datetime.now().strftime("%d %b %Y, %I:%M %p")

    st.markdown(f"""
<div style="background:white; border-left:8px solid {colour}; padding:16px 20px;
            border-radius:8px; box-shadow:0 1px 4px rgba(0,0,0,.12); margin-top:16px;">
  <div style="font-size:13px; color:#666;">Reference No: {ref_no} &nbsp;|&nbsp; {timestamp}</div>
  <div style="font-size:22px; font-weight:700; color:{colour}; margin-top:6px;">{icon} {label}</div>
  <div style="font-size:15px; color:#1A1A2E; margin-top:4px;">
    Applicant: {html.escape(name)} &nbsp;|&nbsp; Scheme: {html.escape(scheme['title'])}</div>
</div>
""", unsafe_allow_html=True)

    total = len(scheme["rules"])
    passed = sum(ok for _, ok in decision.checks)
    rules_text = "Not checked yet" if decision.status == "NEEDS_INFO" else f"{passed}/{total}"

    m1, m2 = st.columns(2)
    m1.metric("Documents provided", f"{len(uploaded_docs)}/{len(scheme['docs'])}")
    m2.metric("Rules passed", rules_text)

    with st.expander("Why this decision?", expanded=True):
        if decision.checks:
            for msg, ok in decision.checks:
                st.write("✅" if ok else "❌", msg)
        else:
            for reason in decision.reasons:
                st.write("•", reason)