"""AI Document Processing module (Step 4 of Govt Office AI flow).

Extracts/normalizes fields from structured DigiLocker or submitted documents,
checks required fields & semantic consistency, and produces officer findings
plus citizen-friendly instructions.

Supports:
- Local Ollama server (default: llama3.2:3b)
- Cloud API key placeholder (gemini / openai_compatible)
- Deterministic smart fallback if LLM is offline or unconfigured
"""

from dataclasses import asdict, dataclass, field
import json
import urllib.error
import urllib.request

from backend.config import LLMConfig
from backend.digilocker import DigiLockerDocument


@dataclass
class AIProcessingResult:
    provider_used: str
    model_used: str
    extracted_fields: dict = field(default_factory=dict)
    missing_or_flagged_fields: list[str] = field(default_factory=list)
    semantic_notes: list[str] = field(default_factory=list)
    recommendation: str = "NEEDS_INFO"  # APPROVE | REJECT | NEEDS_INFO
    confidence: float = 0.85
    summary: str = ""
    citizen_instructions: str = ""
    used_fallback: bool = False

    def to_dict(self) -> dict:
        return asdict(self)


def _build_prompt(
    form_data: dict,
    digilocker_docs: list[DigiLockerDocument] | None,
    raw_doc_notes: str,
) -> str:
    docs_payload = [
        {
            "doc_type": d.doc_type,
            "issuer": d.issuer,
            "doc_number": d.doc_number,
            "issued_date": d.issued_date.isoformat(),
            "expiry_date": d.expiry_date.isoformat() if d.expiry_date else None,
            "verified_signature": d.verified_signature,
            "fields": d.fields,
        }
        for d in (digilocker_docs or [])
    ]
    payload = {
        "scheme": "Scholarship Checking Scheme (Age 17-25, Income <= 250000, Marks >= 60%, Required docs: aadhaar, income_certificate, marksheet)",
        "applicant_form": form_data,
        "digilocker_documents": docs_payload,
        "additional_document_text": raw_doc_notes.strip(),
    }
    return (
        "You are an AI government document verification assistant. "
        "Analyze the submitted scholarship application and documents, extract/verify fields, "
        "flag any missing/expired/mismatched data, and return ONLY valid JSON with these exact keys:\n"
        '{\n'
        '  "extracted_fields": {"name": str, "age": int, "annual_income": int, "marks_percent": int},\n'
        '  "missing_or_flagged_fields": [str],\n'
        '  "semantic_notes": [str],\n'
        '  "recommendation": "APPROVE" | "REJECT" | "NEEDS_INFO",\n'
        '  "confidence": float,\n'
        '  "summary": str,\n'
        '  "citizen_instructions": str\n'
        '}\n\n'
        f"Application Data:\n{json.dumps(payload, indent=2)}"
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
    content = data["message"]["content"]
    return json.loads(content)


def _call_cloud_placeholder(prompt: str, config: LLMConfig) -> dict:
    """Placeholder for Gemini / OpenAI-compatible API when LLM_API_KEY is configured."""
    if not config.api_key or config.api_key == "your-api-key-here":
        raise RuntimeError("Cloud LLM API key placeholder is not configured.")
    raise NotImplementedError(
        f"Cloud provider '{config.provider}' hook is ready; wire HTTP call with LLM_API_KEY."
    )


def _deterministic_fallback(
    form_data: dict,
    digilocker_docs: list[DigiLockerDocument] | None,
    raw_doc_notes: str,
    reason: str = "",
) -> AIProcessingResult:
    docs = digilocker_docs or []
    doc_types = set(form_data.get("documents", []))
    required = ["aadhaar", "income_certificate", "marksheet"]
    missing = [d for d in required if d not in doc_types]

    flagged: list[str] = [f"Missing document: {d}" for d in missing]
    notes: list[str] = []

    if docs:
        notes.append(f"Processed {len(docs)} structured DigiLocker e-document(s).")
        names = {d.fields.get("name", "").strip().lower() for d in docs if d.fields.get("name")}
        if len(names) > 1:
            flagged.append("Name variation detected across DigiLocker documents")
            notes.append("Semantic check flagged minor/partial name difference between documents.")
    elif raw_doc_notes.strip():
        notes.append("Processed submitted document text snippet.")
    else:
        notes.append("No DigiLocker e-documents attached; relying on applicant form fields.")

    age = int(form_data.get("age", 0))
    income = int(form_data.get("annual_income", 0))
    marks = int(form_data.get("marks_percent", 0))

    if missing or any("Name variation" in f for f in flagged):
        rec = "NEEDS_INFO"
        summary = "Application requires additional or corrected documentation before approval."
        instructions = "Please upload/sync all 3 required documents and ensure names match across records."
    elif not (17 <= age <= 25) or income > 250000 or marks < 60:
        rec = "REJECT"
        summary = "All documents checked; applicant does not meet scholarship eligibility thresholds."
        instructions = "Review the eligibility criteria (Age 17-25, Income <= ₹2,50,000, Marks >= 60%)."
    else:
        rec = "APPROVE"
        summary = "AI verification found consistent fields and full eligibility compliance."
        instructions = "No further action needed. Awaiting final officer sign-off."

    if reason:
        notes.append(f"Fallback mode active ({reason}).")

    return AIProcessingResult(
        provider_used="fallback",
        model_used="deterministic-rules-v1",
        extracted_fields={
            "name": form_data.get("name", ""),
            "age": age,
            "annual_income": income,
            "marks_percent": marks,
        },
        missing_or_flagged_fields=flagged,
        semantic_notes=notes,
        recommendation=rec,
        confidence=0.92 if not missing else 0.85,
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
    """Run Step 4 AI document processing via Ollama, cloud placeholder, or fallback."""
    cfg = config or LLMConfig.from_env()
    if cfg.provider == "mock":
        return _deterministic_fallback(form_data, digilocker_docs, raw_doc_notes, reason="mock mode")

    prompt = _build_prompt(form_data, digilocker_docs, raw_doc_notes)
    try:
        if cfg.provider == "ollama":
            parsed = _call_ollama(prompt, cfg)
        else:
            parsed = _call_cloud_placeholder(prompt, cfg)

        rec = str(parsed.get("recommendation", "NEEDS_INFO")).upper()
        if rec not in ("APPROVE", "REJECT", "NEEDS_INFO"):
            rec = "NEEDS_INFO"

        return AIProcessingResult(
            provider_used=cfg.provider,
            model_used=cfg.model,
            extracted_fields=parsed.get("extracted_fields") or {
                "name": form_data.get("name", ""),
                "age": form_data.get("age", 0),
                "annual_income": form_data.get("annual_income", 0),
                "marks_percent": form_data.get("marks_percent", 0),
            },
            missing_or_flagged_fields=list(parsed.get("missing_or_flagged_fields") or []),
            semantic_notes=list(parsed.get("semantic_notes") or []),
            recommendation=rec,
            confidence=float(parsed.get("confidence", 0.85)),
            summary=str(parsed.get("summary", "AI document check completed.")),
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
            reason=type(exc).__name__,
        )
