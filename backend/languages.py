"""Language capability metadata for the portal UI and future voice integrations."""

SCHEDULED_LANGUAGES = {
    "as": "Assamese",
    "bn": "Bengali",
    "brx": "Bodo",
    "doi": "Dogri",
    "gu": "Gujarati",
    "hi": "Hindi",
    "kn": "Kannada",
    "ks": "Kashmiri",
    "kok": "Konkani",
    "mai": "Maithili",
    "ml": "Malayalam",
    "mni": "Manipuri",
    "mr": "Marathi",
    "ne": "Nepali",
    "or": "Odia",
    "pa": "Punjabi",
    "sa": "Sanskrit",
    "sat": "Santali",
    "sd": "Sindhi",
    "ta": "Tamil",
    "te": "Telugu",
    "ur": "Urdu",
}

DEMONSTRATION_CAPABILITIES = {
    "text": {"hi", "ta", "en"},
    "speech_to_text": set(),
    "text_to_speech": set(),
    "translation": set(),
}


def get_language_name(code: str) -> str:
    return SCHEDULED_LANGUAGES.get(code, "English")


def capability_status(feature: str, language_code: str) -> str:
    """Report actual integration status rather than implying provider support."""
    if language_code in DEMONSTRATION_CAPABILITIES.get(feature, set()):
        return "available"
    if language_code == "en":
        return "available"
    return "not-configured"
