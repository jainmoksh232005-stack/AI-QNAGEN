"""Configurable implementation choices and LLM settings for QnaGen."""

import os
from pathlib import Path


def _load_dotenv_if_present() -> None:
    """Populate unset environment variables from a local .env file if present."""
    env_path = Path(__file__).resolve().parent / ".env"
    if not env_path.is_file():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


_load_dotenv_if_present()


def _positive_int(name: str, default: int, *, minimum: int = 1) -> int:
    error = f"{name} must be an integer of at least {minimum}."
    try:
        value = int(os.getenv(name, str(default)))
    except ValueError as exc:
        raise ValueError(error) from exc
    if value < minimum:
        raise ValueError(error)
    return value


def get_setting(name: str, default: str = "") -> str:
    """Read a string setting from environment variables or active Streamlit secrets."""
    env_val = os.getenv(name)
    if env_val is not None and env_val.strip():
        return env_val.strip()
    try:
        from streamlit import runtime, secrets

        if runtime.exists() and name in secrets:
            secret_val = str(secrets[name]).strip()
            if secret_val:
                return secret_val
    except Exception:
        pass
    return default


MAX_FILE_MB = _positive_int("QNAGEN_MAX_FILE_MB", 20)
MAX_COMBINED_PAGES = _positive_int("QNAGEN_MAX_PAGES", 600)
CHUNK_CHARS = _positive_int("QNAGEN_CHUNK_CHARS", 6000, minimum=100)
MAX_CHUNKS = _positive_int("QNAGEN_MAX_CHUNKS", 8)
MAX_RETRIES = _positive_int("QNAGEN_MAX_RETRIES", 2)
OLLAMA_MODEL = get_setting("QNAGEN_OLLAMA_MODEL", "qwen3.5:9b")
OLLAMA_BASE_URL = get_setting("QNAGEN_OLLAMA_BASE_URL", "http://localhost:11434")
MAX_QUESTIONS = 15

DEFAULT_GEMINI_MODEL = "gemini-3.5-flash-lite"
DEFAULT_GROQ_MODEL = "llama-3.3-70b-versatile"
DEFAULT_OPENAI_MODEL = "gpt-4o-mini"
DEFAULT_OPENAI_BASE_URL = "https://api.openai.com/v1"
