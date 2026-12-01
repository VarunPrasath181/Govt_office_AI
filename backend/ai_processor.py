"""System One (Ollama d1:3b /v1/systemone) + Deterministic Guardrail + RAG Explainer.

Supports:
- Ollama System One API (`POST /v1/systemone` with `d1:3b`): returns typed
  structured choices (`APPROVE`/`REJECT`/`NEEDS_INFO`), boolean checks, and
  real calibrated probabilities without token-generation overhead.
- Standard Ollama chat (`POST /api/chat`)
- Cloud API placeholder (`gemini` / `openai_compatible`)
- Deterministic fallback (`backend.rules.check_application`)
"""

from dataclasses import asdict, dataclass, field
from datetime import date
import json
import urllib.error
import urllib.request

from backend.config import LLMConfig
from backend.digilocker import DigiLockerDocument
from backend.rag import retrieve_guidelines
from backend.rules import Decision, check_application

_STATUS_TO_REC = {
    "APPROVED": "APPROVE",
    "REJECTED": "REJECT",
    "NEEDS_INFO": "NEEDS_INFO",
}


@dataclass
class AIProcessingResult:
    provider_used: str
    model_used: str
    extracted_fields: dict = field(default_factory=dict)
    missing_or_flagged_fields: list[str] = field(default_factory=list)
    semantic_notes: list[str] = field(default_factory=list)
    cited_guidelines: list[dict] = field(default_factory=list)
    recommendation: str = "NEEDS_INFO"  # APPROVE | REJECT | NEEDS_INFO
    confidence: float = 0.85
    summary: str = ""
    citizen_instructions: str = ""
    used_fallback: bool = False
    raw_systemone: dict = field(default_factory=dict)

    def to_dict(self) -> dict:
        return asdict(self)


def _build_rag_query(form_data: dict, digilocker_docs: list[DigiLockerDocument] | None) -> str:
    parts = [
        f"age {form_data.get('age', '')}",
        f"income {form_data.get('annual_income', '')}",
        f"marks {form_data.get('marks_percent', '')}",
        " ".join(form_data.get("documents", [])),
    ]
    if digilocker_docs:
        parts.append("expiry signature name consistency")
    return " ".join(parts)


def _build_systemone_state(
    form_data: dict,
    digilocker_docs: list[DigiLockerDocument] | None,
    retrieved_sections: list[dict],
    raw_doc_notes: str,
) -> str:
    today = date.today()
    docs_summary = [
        {
            "doc_type": d.doc_type,
            "issuer": d.issuer,
            "expiry_date": d.expiry_date.isoformat() if d.expiry_date else None,
            "is_expired": bool(d.expiry_date is not None and d.expiry_date < today),
            "verified_signature": d.verified_signature,
            "fields": d.fields,
        }
        for d in (digilocker_docs or [])
    ]
    provided = set(form_data.get("documents", []))
    missing = [d for d in ("aadhaar", "income_certificate", "marksheet") if d not in provided]
    state_obj = {
        "current_date": today.isoformat(),
        "applicant_form": form_data,
        "missing_required_documents": missing,
        "digilocker_documents": docs_summary,
        "additional_document_text": raw_doc_notes.strip(),
        "official_guidelines": [
            f"{s['section_id']} ({s['title']}): {s['text']}" for s in retrieved_sections
        ],
    }
    return json.dumps(state_obj, indent=2)


def _call_systemone(state_text: str, config: LLMConfig) -> dict:
    """Call Ollama's /v1/systemone endpoint with d1:3b."""
    url = f"{config.ollama_base_url}/v1/systemone"
    body = json.dumps({
        "model": config.model,
        "state": state_text,
        "questions": {
            "decision": {
                "type": "choice",
                "instructions": "Select the scholarship application decision based on the guidelines and applicant data.",
                "criteria": {
                    "APPROVE": "All 3 required documents present, valid/unexpired, names consistent, age 17-25, annual_income <= 250000, marks_percent >= 60",
                    "REJECT": "All 3 required documents present and valid/unexpired, but age, annual_income, or marks_percent fail eligibility limits",
                    "NEEDS_INFO": "One or more required documents are missing, expired (is_expired=true), or have a name/record mismatch",
                },
            },
            "name_consistent": {
                "type": "choice",
                "instructions": "Is the applicant's name consistent across the form and all documents?",
                "criteria": {
                    "consistent": "All document names match the applicant name",
                    "mismatch": "A document has a different or abbreviated name",
                },
            },
        },
    }).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=config.timeout_seconds) as resp:
        return json.loads(resp.read().decode("utf-8"))


def _extract_systemone_answer(raw: dict, question_key: str) -> tuple[str | None, float | None]:
    """Extract (chosen_label, probability) from Ollama /v1/systemone response."""
    answers = raw.get("answers") or raw.get("results") or raw
    entry = answers.get(question_key)
    if isinstance(entry, dict):
        choice = entry.get("answer") or entry.get("choice") or entry.get("value")
        probs = entry.get("probabilities") or entry.get("probs") or {}
        prob = entry.get("probability") or entry.get("confidence")
        if prob is None and isinstance(probs, dict) and choice in probs:
            prob = probs[choice]
        return (str(choice) if choice is not None else None, float(prob) if prob is not None else None)
    return (None, None)


def _build_explainer_prompt(
    form_data: dict,
    system1_decision: Decision,
    retrieved_sections: list[dict],
    raw_doc_notes: str,
) -> str:
    verdict = _STATUS_TO_REC.get(system1_decision.status, "NEEDS_INFO")
    checks_payload = [
        {"name": c.name, "passed": c.passed, "detail": c.detail, "category": c.category}
        for c in system1_decision.checks
    ]
    payload = {
        "system1_authoritative_verdict": verdict,
        "system1_reasons": system1_decision.reasons,
        "system1_checks": checks_payload,
        "retrieved_official_guidelines": retrieved_sections,
        "applicant_form": form_data,
        "additional_document_text": raw_doc_notes.strip(),
    }
    return (
        "You are a government scheme explanation assistant. "
        "The deterministic System 1 Decision Model has already computed `system1_authoritative_verdict` "
        "and `system1_checks`. Cite the relevant Section IDs and output ONLY valid JSON with these keys:\n"
        '{\n'
        '  "semantic_notes": [str],\n'
        '  "summary": str,\n'
        '  "citizen_instructions": str\n'
        '}\n\n'
        f"Verified Case Data:\n{json.dumps(payload, indent=2)}"
    )


def _call_ollama(prompt: str, config: LLMConfig) -> dict:
    url = f"{config.ollama_base_url}/api/chat"
    body = json.dumps({
        "model": config.model,
        "messages": [{"role": "user", "content": prompt}],
        "format": "json",
        "stream": False,
        "options": {"temperature": 0.1},
    }).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=config.timeout_seconds) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    return json.loads(data["message"]["content"])


def _call_cloud_placeholder(prompt: str, config: LLMConfig) -> dict:
    """Placeholder for Gemini / OpenAI-compatible API when LLM_API_KEY is configured."""
    if not config.api_key or config.api_key == "your-api-key-here":
        raise RuntimeError("Cloud LLM API key placeholder is not configured.")
    raise NotImplementedError(
        f"Cloud provider '{config.provider}' hook is ready; wire HTTP call with LLM_API_KEY."
    )


def _deterministic_explainer_fallback(
    form_data: dict,
    system1_decision: Decision,
    digilocker_docs: list[DigiLockerDocument] | None,
    raw_doc_notes: str,
    cited_guidelines: list[dict],
    reason: str = "",
) -> AIProcessingResult:
    verdict = _STATUS_TO_REC.get(system1_decision.status, "NEEDS_INFO")
    confidence = float(system1_decision.score_summary.get("calibrated_confidence", 0.85))
    flagged = [c.detail for c in system1_decision.checks if not c.passed]

    notes = [f"Evaluated {len(system1_decision.checks)} deterministic rule/document check(s)."]
    if digilocker_docs:
        notes.append(f"Verified {len(digilocker_docs)} structured DigiLocker e-document(s).")
    elif raw_doc_notes.strip():
        notes.append("Included extracted OCR/document text in review.")
    if reason:
        notes.append(f"Fallback active ({reason}).")

    if verdict == "APPROVE":
        summary = "All documents, cross-checks, and statutory eligibility criteria (Sections 2–5) are satisfied."
        instructions = "No further action needed. Application forwarded for final officer sign-off."
    elif verdict == "REJECT":
        summary = "All required documents were checked, but eligibility criteria were not met: " + "; ".join(system1_decision.reasons)
        instructions = "Review the eligibility thresholds (Age 17–25, Income <= ₹2,50,000, Marks >= 60%)."
    else:
        summary = "Application needs additional or corrected documentation: " + "; ".join(system1_decision.reasons)
        instructions = "Please upload or renew the flagged document(s) and re-submit."

    return AIProcessingResult(
        provider_used="system1-fallback",
        model_used="deterministic-decision-v1",
        extracted_fields={
            "name": form_data.get("name", ""),
            "age": int(form_data.get("age", 0)),
            "annual_income": int(form_data.get("annual_income", 0)),
            "marks_percent": int(form_data.get("marks_percent", 0)),
        },
        missing_or_flagged_fields=flagged,
        semantic_notes=notes,
        cited_guidelines=cited_guidelines,
        recommendation=verdict,
        confidence=confidence,
        summary=summary,
        citizen_instructions=instructions,
        used_fallback=True,
    )


def process_documents_with_ai(
    form_data: dict,
    digilocker_docs: list[DigiLockerDocument] | None = None,
    raw_doc_notes: str = "",
    config: LLMConfig | None = None,
) -> AIProcessingResult:
    """Run System One (d1:3b /v1/systemone) + deterministic rules + RAG citations."""
    cfg = config or LLMConfig.from_env()

    guardrail = check_application(form_data, digilocker_docs=digilocker_docs)
    guardrail_verdict = _STATUS_TO_REC.get(guardrail.status, "NEEDS_INFO")
    guardrail_conf = float(guardrail.score_summary.get("calibrated_confidence", 0.85))
    flagged = [c.detail for c in guardrail.checks if not c.passed]

    retrieved_chunks = retrieve_guidelines(_build_rag_query(form_data, digilocker_docs), top_k=3)
    cited = [
        {"section_id": c.section_id, "title": c.title, "text": c.text}
        for c in retrieved_chunks
    ]

    if cfg.provider == "mock":
        return _deterministic_explainer_fallback(
            form_data, guardrail, digilocker_docs, raw_doc_notes, cited, reason="mock mode"
        )

    try:
        if cfg.provider == "systemone":
            state_text = _build_systemone_state(form_data, digilocker_docs, cited, raw_doc_notes)
            raw = _call_systemone(state_text, cfg)
            d1_choice, d1_prob = _extract_systemone_answer(raw, "decision")
            name_choice, name_prob = _extract_systemone_answer(raw, "name_consistent")
            rec = d1_choice if d1_choice in ("APPROVE", "REJECT", "NEEDS_INFO") else guardrail_verdict
            conf = d1_prob if d1_prob is not None else guardrail_conf
            notes = [
                f"d1:3b System One decision: {rec} (p={conf:.3f})",
                f"d1:3b name_consistent: {name_choice} (p={name_prob:.3f})" if name_prob is not None else f"d1:3b name_consistent: {name_choice}",
            ]
            if rec == "APPROVE":
                summary = "d1:3b System One approved the application after verifying documents, consistency, and eligibility guidelines."
                instructions = "No further action needed. Application forwarded for final officer sign-off."
            elif rec == "REJECT":
                summary = "d1:3b System One rejected the application based on scheme eligibility guidelines."
                instructions = "Review the eligibility thresholds (Age 17–25, Income <= ₹2,50,000, Marks >= 60%)."
            else:
                summary = "d1:3b System One flagged missing, expired, or inconsistent documentation (NEEDS_INFO)."
                instructions = "Please upload, renew, or correct the flagged document(s) and re-submit."
            return AIProcessingResult(
                provider_used="systemone",
                model_used=cfg.model,
                extracted_fields={
                    "name": form_data.get("name", ""),
                    "age": int(form_data.get("age", 0)),
                    "annual_income": int(form_data.get("annual_income", 0)),
                    "marks_percent": int(form_data.get("marks_percent", 0)),
                },
                missing_or_flagged_fields=flagged,
                semantic_notes=notes,
                cited_guidelines=cited,
                recommendation=rec,
                confidence=conf,
                summary=summary,
                citizen_instructions=instructions,
                used_fallback=False,
                raw_systemone=raw,
            )

        if cfg.provider == "ollama":
            prompt = _build_explainer_prompt(form_data, guardrail, cited, raw_doc_notes)
            parsed = _call_ollama(prompt, cfg)
        else:
            prompt = _build_explainer_prompt(form_data, guardrail, cited, raw_doc_notes)
            parsed = _call_cloud_placeholder(prompt, cfg)

        return AIProcessingResult(
            provider_used=f"system1+{cfg.provider}",
            model_used=cfg.model,
            extracted_fields={
                "name": form_data.get("name", ""),
                "age": int(form_data.get("age", 0)),
                "annual_income": int(form_data.get("annual_income", 0)),
                "marks_percent": int(form_data.get("marks_percent", 0)),
            },
            missing_or_flagged_fields=flagged,
            semantic_notes=list(parsed.get("semantic_notes") or []),
            cited_guidelines=cited,
            recommendation=guardrail_verdict,
            confidence=guardrail_conf,
            summary=str(parsed.get("summary", "System 1 + RAG assessment completed.")),
            citizen_instructions=str(
                parsed.get("citizen_instructions", "Track your application status below.")
            ),
            used_fallback=False,
        )
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, KeyError, ValueError, RuntimeError, NotImplementedError) as exc:
        return _deterministic_explainer_fallback(
            form_data,
            guardrail,
            digilocker_docs,
            raw_doc_notes,
            cited,
            reason=type(exc).__name__,
        )
