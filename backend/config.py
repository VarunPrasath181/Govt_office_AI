"""Configuration for System One (d1:3b), LLM Explainer, API key placeholder, and Ollama."""

from dataclasses import dataclass
import os
from dotenv import load_dotenv
load_dotenv()
DEFAULT_SYSTEMONE_MODEL = "d1:3b"
DEFAULT_OLLAMA_MODEL = "d1:3b"


@dataclass
class LLMConfig:
    provider: str = "systemone"       # "systemone" | "ollama" | "gemini" | "openai_compatible" | "mock"
    model: str = DEFAULT_SYSTEMONE_MODEL
    api_key: str = ""                 # Placeholder for cloud API key
    ollama_base_url: str = "http://localhost:11434"
    timeout_seconds: int = 30

    @classmethod
    def from_env(cls) -> "LLMConfig":
        return cls(
            provider=os.getenv("LLM_PROVIDER", "systemone").strip().lower(),
            model=os.getenv("LLM_MODEL", DEFAULT_SYSTEMONE_MODEL).strip(),
            api_key=os.getenv("LLM_API_KEY", "").strip(),
            ollama_base_url=os.getenv("OLLAMA_BASE_URL", "http://localhost:11434").strip().rstrip("/"),
        )
