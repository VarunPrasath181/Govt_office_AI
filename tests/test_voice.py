"""Tests for Whisper STT, multilingual translation, and voice assistant intent routing."""

import io
import wave

from backend.config import LLMConfig
from backend.languages import SUPPORTED_LANGUAGES, translate_text
from backend.voice import transcribe_audio
from backend.voice_assistant import handle_voice_command


def _make_silent_wav_bytes(duration_sec: float = 0.5, sample_rate: int = 16000) -> bytes:
    buf = io.BytesIO()
    with wave.open(buf, "wb") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(b"\x00\x00" * int(duration_sec * sample_rate))
    return buf.getvalue()


def test_supported_languages_configured():
    assert set(SUPPORTED_LANGUAGES.keys()) == {"en", "hi", "ta"}


def test_transcribe_audio_empty_and_local_whisper():
    empty = transcribe_audio(b"")
    assert empty["error"]

    wav_bytes = _make_silent_wav_bytes()
    res = transcribe_audio(wav_bytes, language_hint="en", config=LLMConfig(provider="mock"))
    assert res["provider"] == "faster-whisper-local"
    assert res["error"] == ""


def test_translate_text_mock_and_english_noop():
    cfg = LLMConfig(provider="mock")
    assert translate_text("Hello", "en", source_lang="en", config=cfg) == "Hello"
    assert translate_text("Income limit is ₹2,50,000", "hi", source_lang="en", config=cfg) == "Income limit is ₹2,50,000"


def test_voice_assistant_intents_mock():
    cfg = LLMConfig(provider="mock")

    # 1. Switch language
    r1 = handle_voice_command("Please switch language to Hindi", "en", "en", "scholarship", config=cfg)
    assert r1["switch_language"] == "hi"

    # 2. Autofill fields
    r2 = handle_voice_command(
        "My name is Aarav Sharma, age 20, income 180000, marks 84",
        "en",
        "en",
        "scholarship",
        config=cfg,
    )
    assert r2["fill_fields"]["name"] == "Aarav Sharma"
    assert r2["fill_fields"]["age"] == 20
    assert r2["fill_fields"]["annual_income"] == 180000
    assert r2["fill_fields"]["marks_percent"] == 84

    # 3. RAG guideline question
    r3 = handle_voice_command(
        "What is the maximum annual income?",
        "en",
        "en",
        "scholarship",
        config=cfg,
    )
    assert r3["citations"]
    assert "Section 3" in r3["reply_en"]
