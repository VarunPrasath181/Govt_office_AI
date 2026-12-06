"""System One (Ollama d1:3b /v1/systemone) + ChromaDB RAG Primary Decision Engine.

In `systemone` mode, `d1:3b` evaluates all 5 verification dimensions directly
from the ChromaDB-retrieved official scheme guidelines without calling
hardcoded `rules.py` eligibility logic.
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
from backend.engine import evaluate as evaluate_catalogue_scheme
from backend.schemes import SCHEMES

_STATUS_TO_REC = {
    "APPROVED": "APPROVE",
    "REJECTED": "REJECT",
    "NEEDS_INFO": "NEEDS_INFO",
}


def _apply_deterministic_guardrail(
    form_data: dict,
    digilocker_docs: list[DigiLockerDocument] | None,
    scheme_id: str,
    ai_recommendation: str,
) -> str:
    """Prevent AI output from overriding a failing deterministic document or eligibility rule."""
    if scheme_id == "scholarship" or scheme_id not in SCHEMES:
        decision = check_application(form_data, digilocker_docs=digilocker_docs)
    else:
        catalogue_data = dict(form_data)
        catalogue_data.setdefault("age", form_data.get("age", 0))
        catalogue_data["income"] = form_data.get("income", form_data.get("annual_income", 0))
        catalogue_data["marks"] = form_data.get("marks", form_data.get("marks_percent", 0))
        decision = evaluate_catalogue_scheme(
            SCHEMES[scheme_id],
            catalogue_data,
            form_data.get("documents", []),
        )
    deterministic = _STATUS_TO_REC.get(decision.status, "NEEDS_INFO")
    if deterministic == "NEEDS_INFO":
        return "NEEDS_INFO"
    if deterministic == "REJECT":
        return "REJECT"
    return ai_recommendation


@dataclass
class AIProcessingResult:
    provider_used: str
    model_used: str
    extracted_fields: dict = field(default_factory=dict)
    missing_or_flagged_fields: list[str] = field(default_factory=list)
    semantic_notes: list[str] = field(default_factory=list)
    cited_guidelines: list[dict] = field(default_factory=list)
    checks: list[dict] = field(default_factory=list)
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
        f"{key} {value}"
        for key, value in form_data.items()
        if key not in {"name", "documents"}
    ]
    parts.append(" ".join(form_data.get("documents", [])))
    if digilocker_docs:
        parts.append("expiry signature name consistency mandatory documents")
    return " ".join(parts)


def _build_systemone_state(
    form_data: dict,
    digilocker_docs: list[DigiLockerDocument] | None,
    retrieved_sections: list[dict],
    raw_doc_notes: str,
    scheme_id: str,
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
    state_obj = {
        "scheme_id": scheme_id,
        "current_date": today.isoformat(),
        "applicant_form": form_data,
        "digilocker_documents": docs_summary,
        "additional_document_text": raw_doc_notes.strip(),
        "retrieved_guidelines": [
            f"{s['section_id']} ({s['title']}) [{s.get('source_status', 'unverified')}]: {s['text']}"
            for s in retrieved_sections
        ],
    }
    return json.dumps(state_obj, indent=2)


def _call_systemone(state_text: str, config: LLMConfig) -> dict:
    """Call Ollama's /v1/systemone endpoint with d1:3b across all 5 verification dimensions."""
    url = f"{config.ollama_base_url}/v1/systemone"
    body = json.dumps({
        "model": config.model,
        "state": state_text,
        "questions": {
            "documents_complete": {
                "type": "choice",
                "instructions": "Are all mandatory documents required by the official guidelines present?",
                "criteria": {
                    "complete": "All mandatory documents listed in the guidelines are submitted",
                    "incomplete": "One or more mandatory documents are missing",
                },
            },
            "documents_valid": {
                "type": "choice",
                "instructions": "Are all submitted documents valid and unexpired as of current_date?",
                "criteria": {
                    "valid": "All documents are unexpired (is_expired is false or null)",
                    "expired_or_invalid": "A time-bound document is expired (is_expired is true)",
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
            "eligibility_met": {
                "type": "choice",
                "instructions": "Does the applicant satisfy all eligibility criteria for the selected scheme, including numeric, categorical, residency, and consent conditions stated in the retrieved guidelines?",
                "criteria": {
                    "eligible": "Applicant meets all numeric/statutory criteria in the guidelines",
                    "ineligible": "Applicant fails one or more criteria (e.g. age, income ceiling, or marks)",
                },
            },
            "decision": {
                "type": "choice",
                "instructions": "Select the preliminary application assessment based on the retrieved guidelines, treating demonstration or unverified sources as non-official.",
                "criteria": {
                    "APPROVE": "documents_complete=complete, documents_valid=valid, name_consistent=consistent, and eligibility_met=eligible",
                    "REJECT": "Documents are complete and valid, but eligibility_met=ineligible",
                    "NEEDS_INFO": "documents_complete=incomplete, documents_valid=expired_or_invalid, or name_consistent=mismatch",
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
    retrieved_sections: list[dict],
    raw_doc_notes: str,
) -> str:
    payload = {
        "retrieved_guidelines": retrieved_sections,
        "applicant_form": form_data,
        "additional_document_text": raw_doc_notes.strip(),
    }
    return (
        "You are a government scheme verification assistant. "
        "Evaluate the application against the retrieved guideline sections, respect each source's status, cite Section IDs, "
        "and return ONLY valid JSON with these keys:\n"
        '{\n'
        '  "recommendation": "APPROVE" | "REJECT" | "NEEDS_INFO",\n'
        '  "confidence": float,\n'
        '  "semantic_notes": [str],\n'
        '  "summary": str,\n'
        '  "citizen_instructions": str\n'
        '}\n\n'
        f"Case Data:\n{json.dumps(payload, indent=2)}"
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
    """Call BYOK cloud endpoints (Gemini REST API or OpenAI-compatible)."""
    if not config.api_key or config.api_key == "your-api-key-here":
        raise RuntimeError("Cloud LLM API key placeholder is not configured.")
    if config.provider == "gemini":
        model_id = config.model if "gemini" in config.model.lower() else "gemini-3.5-flash-lite"
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{model_id}:generateContent?key={config.api_key}"
        )
        body = json.dumps({
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {
                "temperature": 0.1,
                "responseMimeType": "application/json",
            },
        }).encode("utf-8")
        req = urllib.request.Request(
            url,
            data=body,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=config.timeout_seconds) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        text = data["candidates"][0]["content"]["parts"][0]["text"]
        return json.loads(text)

    if config.provider == "openai_compatible":
        from openai import OpenAI

        client = OpenAI(api_key=config.api_key)
        resp = client.chat.completions.create(
            model=config.model or "gpt-4o-mini",
            messages=[{"role": "user", "content": prompt}],
            response_format={"type": "json_object"},
            temperature=0.1,
        )
        return json.loads(resp.choices[0].message.content or "{}")

    raise NotImplementedError(f"Unsupported cloud provider '{config.provider}'.")


def _deterministic_fallback(
    form_data: dict,
    digilocker_docs: list[DigiLockerDocument] | None,
    raw_doc_notes: str,
    cited_guidelines: list[dict],
    reason: str = "",
    scheme_id: str = "scholarship",
) -> AIProcessingResult:
    if scheme_id == "scholarship" or scheme_id not in SCHEMES:
        decision: Decision = check_application(form_data, digilocker_docs=digilocker_docs)
        checks = [asdict(c) for c in decision.checks]
        calibrated_confidence = float(decision.score_summary.get("calibrated_confidence", 0.85))
    else:
        catalogue_scheme = SCHEMES[scheme_id]
        catalogue_data = dict(form_data)
        catalogue_data.setdefault("age", form_data.get("age", 0))
        catalogue_data["income"] = form_data.get("income", form_data.get("annual_income", 0))
        catalogue_data["marks"] = form_data.get("marks", form_data.get("marks_percent", 0))
        catalogue_decision = evaluate_catalogue_scheme(
            catalogue_scheme,
            catalogue_data,
            form_data.get("documents", []),
        )
        decision = Decision(
            status=catalogue_decision.status,
            reasons=catalogue_decision.reasons,
        )
        checks = [
            {
                "name": msg,
                "passed": bool(passed),
                "detail": msg if passed else msg,
                "category": "eligibility",
            }
            for msg, passed in catalogue_decision.checks
        ]
        calibrated_confidence = 0.85 if catalogue_decision.status != "NEEDS_INFO" else 0.80
    verdict = _STATUS_TO_REC.get(decision.status, "NEEDS_INFO")
    confidence = calibrated_confidence
    flagged = [
        c["detail"] if isinstance(c, dict) else c.detail
        for c in checks
        if not (c["passed"] if isinstance(c, dict) else c.passed)
    ]

    notes = [f"Offline fallback evaluated {len(checks)} check(s)."]
    if reason:
        notes.append(f"Fallback reason: {reason}")

    if verdict == "APPROVE":
        summary = "All documents, cross-checks, and scheme criteria are satisfied."
        instructions = "No further action needed. Application forwarded for final officer sign-off."
    elif verdict == "REJECT":
        summary = "Eligibility criteria not met: " + "; ".join(decision.reasons)
        instructions = "Review the scheme eligibility criteria in the guideline sections."
    else:
        summary = "Additional or corrected documentation needed: " + "; ".join(decision.reasons)
        instructions = "Please upload or renew the flagged document(s) and re-submit."

    return AIProcessingResult(
        provider_used="fallback",
        model_used="deterministic-rules-v1",
        extracted_fields={
            "name": form_data.get("name", ""),
            "age": int(form_data.get("age", 0)),
            "annual_income": int(form_data.get("annual_income", 0)),
            "marks_percent": int(form_data.get("marks_percent", 0)),
        },
        missing_or_flagged_fields=flagged,
        semantic_notes=notes,
        cited_guidelines=cited_guidelines,
        checks=checks,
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
    scheme_id: str = "scholarship",
) -> AIProcessingResult:
    """Run ChromaDB RAG + d1:3b System One as primary decision-maker."""
    cfg = config or LLMConfig.from_env()

    retrieved_chunks = retrieve_guidelines(
        _build_rag_query(form_data, digilocker_docs),
        scheme_id=scheme_id,
        top_k=3,
        config=cfg,
    )
    cited = [
        {
            "section_id": c.section_id,
            "title": c.title,
            "text": c.text,
            "source": c.source,
            "source_status": c.source_status,
        }
        for c in retrieved_chunks
    ]

    if cfg.provider == "mock":
        return _deterministic_fallback(
            form_data,
            digilocker_docs,
            raw_doc_notes,
            cited,
            reason="mock mode",
            scheme_id=scheme_id,
        )

    try:
        if cfg.provider == "systemone":
            state_text = _build_systemone_state(
                form_data, digilocker_docs, cited, raw_doc_notes, scheme_id=scheme_id
            )
            raw = _call_systemone(state_text, cfg)

            doc_comp, p_comp = _extract_systemone_answer(raw, "documents_complete")
            doc_val, p_val = _extract_systemone_answer(raw, "documents_valid")
            name_con, p_name = _extract_systemone_answer(raw, "name_consistent")
            elig_met, p_elig = _extract_systemone_answer(raw, "eligibility_met")
            d1_choice, d1_prob = _extract_systemone_answer(raw, "decision")

            rec = d1_choice if d1_choice in ("APPROVE", "REJECT", "NEEDS_INFO") else "NEEDS_INFO"
            rec = _apply_deterministic_guardrail(
                form_data,
                digilocker_docs,
                scheme_id,
                rec,
            )
            conf = d1_prob if d1_prob is not None else 0.85

            checks = [
                {
                    "name": "Document Completeness (d1:3b)",
                    "passed": doc_comp == "complete",
                    "detail": f"d1:3b={doc_comp}" + (f" (p={p_comp:.2f})" if p_comp is not None else ""),
                    "category": "document",
                },
                {
                    "name": "Document Validity & Expiry (d1:3b)",
                    "passed": doc_val == "valid",
                    "detail": f"d1:3b={doc_val}" + (f" (p={p_val:.2f})" if p_val is not None else ""),
                    "category": "cross_check",
                },
                {
                    "name": "Cross-Document Name Match (d1:3b)",
                    "passed": name_con == "consistent",
                    "detail": f"d1:3b={name_con}" + (f" (p={p_name:.2f})" if p_name is not None else ""),
                    "category": "cross_check",
                },
                {
                    "name": "Scheme Eligibility Criteria (d1:3b)",
                    "passed": elig_met == "eligible",
                    "detail": f"d1:3b={elig_met}" + (f" (p={p_elig:.2f})" if p_elig is not None else ""),
                    "category": "eligibility",
                },
            ]
            flagged = [f"{c['name']}: {c['detail']}" for c in checks if not c["passed"]]
            notes = [f"{c['name']} -> {c['detail']}" for c in checks]

            if rec == "APPROVE":
                summary = "d1:3b System One approved the application against the retrieved scheme guidelines."
                instructions = "No further action needed. Application forwarded for officer sign-off."
            elif rec == "REJECT":
                summary = "d1:3b System One rejected the application based on scheme eligibility guidelines."
                instructions = "Review the scheme eligibility criteria in the cited guideline sections."
            else:
                summary = "d1:3b System One flagged missing, expired, or inconsistent documentation."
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
                checks=checks,
                recommendation=rec,
                confidence=conf,
                summary=summary,
                citizen_instructions=instructions,
                used_fallback=False,
                raw_systemone=raw,
            )

        prompt = _build_explainer_prompt(form_data, cited, raw_doc_notes)
        if cfg.provider == "ollama":
            parsed = _call_ollama(prompt, cfg)
        else:
            parsed = _call_cloud_placeholder(prompt, cfg)

        rec = str(parsed.get("recommendation", "NEEDS_INFO")).upper()
        if rec not in ("APPROVE", "REJECT", "NEEDS_INFO"):
            rec = "NEEDS_INFO"
        rec = _apply_deterministic_guardrail(
            form_data,
            digilocker_docs,
            scheme_id,
            rec,
        )

        return AIProcessingResult(
            provider_used=cfg.provider,
            model_used=cfg.model,
            extracted_fields={
                "name": form_data.get("name", ""),
                "age": int(form_data.get("age", 0)),
                "annual_income": int(form_data.get("annual_income", 0)),
                "marks_percent": int(form_data.get("marks_percent", 0)),
            },
            missing_or_flagged_fields=[],
            semantic_notes=list(parsed.get("semantic_notes") or []),
            cited_guidelines=cited,
            checks=[],
            recommendation=rec,
            confidence=float(parsed.get("confidence", 0.85)),
            summary=str(parsed.get("summary", "AI assessment completed.")),
            citizen_instructions=str(
                parsed.get("citizen_instructions", "Track your application status below.")
            ),
            used_fallback=False,
        )
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, KeyError, ValueError, RuntimeError, NotImplementedError) as exc:
        return _deterministic_fallback(
            form_data,
            digilocker_docs,
            raw_doc_notes,
            cited,
            reason=type(exc).__name__,
            scheme_id=scheme_id,
        )
