"""Speech-to-text module supporting local faster-whisper and BYOK OpenAI Whisper."""

from functools import lru_cache
import io
import tempfile
from pathlib import Path

from backend.config import LLMConfig


@lru_cache(maxsize=1)
def _load_local_whisper(model_size: str = "base"):
    from faster_whisper import WhisperModel

    return WhisperModel(model_size, device="cpu", compute_type="int8")


def transcribe_audio(
    audio_bytes: bytes,
    language_hint: str | None = None,
    config: LLMConfig | None = None,
    filename: str = "audio.wav",
) -> dict:
    """Transcribe audio bytes using BYOK OpenAI Whisper or local faster-whisper."""
    if not audio_bytes:
        return {"text": "", "language": "", "provider": "none", "error": "Empty audio input."}

    cfg = config or LLMConfig.from_env()

    # Optional BYOK OpenAI-compatible Whisper API
    if (
        cfg.provider == "openai_compatible"
        and cfg.api_key
        and cfg.api_key != "your-api-key-here"
    ):
        try:
            from openai import OpenAI

            client = OpenAI(api_key=cfg.api_key)
            bio = io.BytesIO(audio_bytes)
            bio.name = filename
            kwargs = {"model": "whisper-1", "file": bio}
            if language_hint and language_hint != "auto":
                kwargs["language"] = language_hint
            resp = client.audio.transcriptions.create(**kwargs)
            return {
                "text": (getattr(resp, "text", "") or "").strip(),
                "language": language_hint or "auto",
                "provider": "openai-whisper",
                "error": "",
            }
        except Exception as exc:
            return {
                "text": "",
                "language": "",
                "provider": "openai-whisper",
                "error": f"Cloud Whisper failed: {exc}",
            }

    # Local faster-whisper (default)
    suffix = Path(filename).suffix or ".wav"
    tmp_path = None
    try:
        import numpy as np
        import soundfile as sf

        model = _load_local_whisper("base")
        try:
            audio_np, sr = sf.read(io.BytesIO(audio_bytes), dtype="float32")
            if audio_np.ndim > 1:
                audio_np = audio_np.mean(axis=1)
            if sr != 16000 and len(audio_np) > 0:
                target_len = int(len(audio_np) * 16000 / sr)
                audio_np = np.interp(
                    np.linspace(0, len(audio_np) - 1, target_len),
                    np.arange(len(audio_np)),
                    audio_np,
                ).astype("float32")
            audio_input = audio_np
        except Exception:
            with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
                tmp.write(audio_bytes)
                tmp_path = tmp.name
            audio_input = tmp_path

        lang_arg = language_hint if language_hint and language_hint != "auto" else None
        segments, info = model.transcribe(audio_input, language=lang_arg, beam_size=1)
        transcript = " ".join(seg.text.strip() for seg in segments if seg.text.strip()).strip()
        return {
            "text": transcript,
            "language": getattr(info, "language", "") or (language_hint or "en"),
            "provider": "faster-whisper-local",
            "error": "",
        }
    except Exception as exc:
        return {
            "text": "",
            "language": "",
            "provider": "faster-whisper-local",
            "error": f"Local Whisper failed: {exc}",
        }
    finally:
        if tmp_path:
            Path(tmp_path).unlink(missing_ok=True)
