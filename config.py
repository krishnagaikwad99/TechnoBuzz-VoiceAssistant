"""Settings read from the .env file (or Streamlit secrets when deployed)."""
import os
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(Path(__file__).parent / ".env", encoding="utf-8-sig")


def get(name: str, default: str = "") -> str:
    value = os.getenv(name, "").strip()
    if value:
        return value
    try:
        import streamlit as st

        return str(st.secrets.get(name, default)).strip()
    except Exception:  # no secrets file
        return default


def groq_api_key() -> str:
    return get("GROQ_API_KEY")


def groq_base_url() -> str:
    return get("GROQ_BASE_URL", "https://api.groq.com/openai/v1")


def chat_models() -> list[str]:
    value = get("GROQ_MODELS", "openai/gpt-oss-20b,openai/gpt-oss-120b")
    return [m.strip() for m in value.split(",") if m.strip()]


def stt_model() -> str:
    return get("GROQ_STT_MODEL", "whisper-large-v3-turbo")


def webhook_url() -> str:
    return get("N8N_WEBHOOK_URL")


LANGUAGES = {
    "English": {"code": "en", "voice": "en-IN-NeerjaNeural"},
    "हिन्दी": {"code": "hi", "voice": "hi-IN-SwaraNeural"},
    "मराठी": {"code": "mr", "voice": "mr-IN-AarohiNeural"},
}
