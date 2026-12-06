"""Voice assistant intent router: translates speech, extracts form fields, or queries RAG."""

import json
import re

from backend.config import LLMConfig
from backend.languages import SUPPORTED_LANGUAGES, _call_chat_llm, translate_text
from backend.rag import answer_guideline_question


def _rule_extract_intent(english_text: str) -> dict:
    """Deterministic fallback intent & field extraction."""
    low = english_text.lower()
    actions: dict = {"switch_language": None, "fill_fields": {}, "question": ""}

    if "hindi" in low:
        actions["switch_language"] = "hi"
    elif "tamil" in low:
        actions["switch_language"] = "ta"
    elif "english" in low:
        actions["switch_language"] = "en"

    name_m = re.search(r"(?:my name is|name is|i am)\s+([a-zA-Z ]{2,40})", english_text, re.IGNORECASE)
    if name_m:
        actions["fill_fields"]["name"] = name_m.group(1).strip().title()

    age_m = re.search(r"(?:age(?: is)?|i am)\s+(\d{1,3})\s*(?:years?|yrs?)?", low)
    if age_m:
        actions["fill_fields"]["age"] = int(age_m.group(1))

    inc_m = re.search(r"(?:income(?: is)?|earn)\s*(?:rs\.?|₹)?\s*([\d,]+)", low)
    if inc_m:
        actions["fill_fields"]["annual_income"] = int(inc_m.group(1).replace(",", ""))

    marks_m = re.search(r"(?:marks?(?: are| is)?|scored)\s*(\d{1,3})\s*%?", low)
    if marks_m:
        actions["fill_fields"]["marks_percent"] = int(marks_m.group(1))

    if any(w in low for w in ("?", "what", "how", "eligible", "income", "marks", "age", "document", "expire")):
        if not actions["fill_fields"] and not actions["switch_language"]:
            actions["question"] = english_text

    return actions


def handle_voice_command(
    transcript: str,
    detected_lang: str,
    portal_lang: str,
    scheme_id: str,
    config: LLMConfig | None = None,
    translator_model: str = "llama3.2:3b",
) -> dict:
    """Process a transcribed voice command, run RAG/actions, and translate response."""
    cfg = config or LLMConfig.from_env()
    english_text = (
        translate_text(transcript, "en", source_lang=detected_lang or "auto", config=cfg, translator_model=translator_model)
        if detected_lang not in ("en", "")
        else transcript.strip()
    )

    intent = _rule_extract_intent(english_text)

    if cfg.provider != "mock":
        try:
            prompt = (
                "You are a government portal voice assistant router. Parse the user's English utterance into JSON with keys:\n"
                '{"switch_language": "en"|"hi"|"ta"|null, '
                '"fill_fields": {"name": str|null, "age": int|null, "annual_income": int|null, "marks_percent": int|null}, '
                '"question": str}\n'
                "If the user is asking a question about scheme rules, put it in `question`. Output ONLY JSON.\n\n"
                f"Utterance: {english_text}"
            )
            raw = _call_chat_llm(prompt, cfg, translator_model=translator_model)
            # Extract JSON block if wrapped in markdown
            m = re.search(r"\{.*\}", raw, re.DOTALL)
            parsed = json.loads(m.group(0) if m else raw)
            llm_fields = {
                k: v for k, v in (parsed.get("fill_fields") or {}).items()
                if v is not None and v != ""
            }
            intent = {
                "switch_language": parsed.get("switch_language") if parsed.get("switch_language") in SUPPORTED_LANGUAGES else None,
                "fill_fields": llm_fields,
                "question": str(parsed.get("question") or "").strip(),
            }
        except Exception:
            pass

    target_lang = intent["switch_language"] or portal_lang or "en"
    reply_en_parts: list[str] = []
    citations: list[dict] = []

    if intent["switch_language"]:
        reply_en_parts.append(f"Switched interface language to {SUPPORTED_LANGUAGES[intent['switch_language']]}.")
    if intent["fill_fields"]:
        filled_desc = ", ".join(f"{k}={v}" for k, v in intent["fill_fields"].items())
        reply_en_parts.append(f"Updated form fields: {filled_desc}.")
    if intent["question"]:
        rag_res = answer_guideline_question(intent["question"], scheme_id=scheme_id, config=cfg)
        reply_en_parts.append(rag_res["answer"])
        citations = rag_res.get("citations", [])

    if not reply_en_parts:
        reply_en_parts.append("I heard you, please ask a question about the scheme or state your name, age, income, and marks.")

    reply_en = " ".join(reply_en_parts)
    reply_localized = (
        translate_text(reply_en, target_lang, source_lang="en", config=cfg, translator_model=translator_model)
        if target_lang != "en"
        else reply_en
    )

    return {
        "transcript": transcript,
        "detected_language": detected_lang,
        "english_text": english_text,
        "switch_language": intent["switch_language"],
        "fill_fields": intent["fill_fields"],
        "reply_en": reply_en,
        "reply_localized": reply_localized,
        "citations": citations,
    }
