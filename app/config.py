"""Konfigurasi aplikasi; nilai rahasia dibaca dari .env."""
import os
from dataclasses import dataclass

from dotenv import load_dotenv

load_dotenv()


@dataclass(frozen=True)
class LLMConfig:
    base_url: str
    api_key: str
    model: str


def get_llm_config() -> LLMConfig:
    keys = ("LLM_BASE_URL", "LLM_API_KEY", "LLM_MODEL")
    values = {key: os.getenv(key, "").strip() for key in keys}
    missing = [key for key, value in values.items() if not value]
    if missing:
        raise RuntimeError("Konfigurasi LLM belum lengkap di .env: " + ", ".join(missing))
    return LLMConfig(values["LLM_BASE_URL"], values["LLM_API_KEY"], values["LLM_MODEL"])
