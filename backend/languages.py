"""Multilingual support and translation via local Ollama or BYOK cloud LLM."""

import json
import urllib.request

from backend.config import LLMConfig

SUPPORTED_LANGUAGES = {
    "en": "English",
    "hi": "Hindi",
    "ta": "Tamil",
}

# Keep backward-compatible name if imported elsewhere
SCHEDULED_LANGUAGES = {k: v for k, v in SUPPORTED_LANGUAGES.items() if k != "en"}


def get_language_name(code: str) -> str:
    return SUPPORTED_LANGUAGES.get(code, "English")


def capability_status(feature: str, language_code: str) -> str:
    if language_code in SUPPORTED_LANGUAGES:
        return "available"
    return "not-configured"


def _call_chat_llm(prompt: str, config: LLMConfig, translator_model: str = "llama3.2:3b") -> str:
    if (
        config.provider == "gemini"
        and config.api_key
        and config.api_key != "your-api-key-here"
    ):
        model_id = config.model if "gemini" in config.model.lower() else "gemini-3.5-flash-lite"
        url = (
            f"https://generativelanguage.googleapis.com/v1beta/models/"
            f"{model_id}:generateContent?key={config.api_key}"
        )
        body = json.dumps({
            "contents": [{"parts": [{"text": prompt}]}],
            "generationConfig": {"temperature": 0.1},
        }).encode("utf-8")
        req = urllib.request.Request(
            url,
            data=body,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=config.timeout_seconds) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        return data["candidates"][0]["content"]["parts"][0]["text"].strip()

    if (
        config.provider == "openai_compatible"
        and config.api_key
        and config.api_key != "your-api-key-here"
    ):
        from openai import OpenAI

        client = OpenAI(api_key=config.api_key)
        resp = client.chat.completions.create(
            model=config.model or "gpt-4o-mini",
            messages=[{"role": "user", "content": prompt}],
            temperature=0.1,
        )
        return (resp.choices[0].message.content or "").strip()

    model_name = translator_model if config.provider == "systemone" else (config.model or translator_model)
    body = json.dumps({
        "model": model_name,
        "messages": [{"role": "user", "content": prompt}],
        "stream": False,
        "options": {"temperature": 0.1},
    }).encode("utf-8")
    req = urllib.request.Request(
        f"{config.ollama_base_url}/api/chat",
        data=body,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=config.timeout_seconds) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    return data["message"]["content"].strip()


def translate_text(
    text: str,
    target_lang: str,
    source_lang: str = "auto",
    config: LLMConfig | None = None,
    translator_model: str = "llama3.2:3b",
) -> str:
    """Translate text into target_lang ('en', 'hi', 'ta') using Ollama or BYOK cloud."""
    cleaned = (text or "").strip()
    if not cleaned:
        return ""
    if target_lang == source_lang or (target_lang == "en" and source_lang == "en"):
        return cleaned

    cfg = config or LLMConfig.from_env()
    if cfg.provider == "mock":
        return cleaned

    target_name = get_language_name(target_lang)
    prompt = (
        f"Translate the following text accurately into {target_name}. "
        "Keep numbers, currency symbols (₹), and section references (e.g. Section 3.1) intact. "
        "Output ONLY the translated text without quotes or commentary.\n\n"
        f"{cleaned}"
    )
    try:
        out = _call_chat_llm(prompt, cfg, translator_model=translator_model)
        return out or cleaned
    except Exception:
        return cleaned
