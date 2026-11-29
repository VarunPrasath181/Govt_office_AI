"""Configuration for LLM provider, API key placeholder, and local Ollama."""

from dataclasses import dataclass
import os


@dataclass
class LLMConfig:
    provider: str = "ollama"          # "ollama" | "gemini" | "openai_compatible" | "mock"
    model: str = "llama3.2:3b"
    api_key: str = ""                 # Placeholder for cloud API key
    ollama_base_url: str = "http://localhost:11434"
    timeout_seconds: int = 20

    @classmethod
    def from_env(cls) -> "LLMConfig":
        return cls(
            provider=os.getenv("LLM_PROVIDER", "ollama").strip().lower(),
            model=os.getenv("LLM_MODEL", "llama3.2:3b").strip(),
            api_key=os.getenv("LLM_API_KEY", "").strip(),
            ollama_base_url=os.getenv("OLLAMA_BASE_URL", "http://localhost:11434").strip().rstrip("/"),
        )
