"""Pick an LLM provider for a user: their own settings first, then the server defaults."""

from app.config import get_settings
from app.models import UserSettings
from app.security import decrypt_secret
from app.services.llm.base import LLMError, LLMProvider, strict_json_schema

__all__ = ["LLMError", "LLMProvider", "get_llm", "strict_json_schema"]


def _server_key(provider: str) -> str:
    s = get_settings()
    return {
        "gemini": s.gemini_api_key,
        "openai": s.openai_api_key,
        "anthropic": s.anthropic_api_key,
        "groq": s.groq_api_key,
        "ollama": "",
    }.get(provider, "")


def get_llm(user_settings: UserSettings | None = None) -> LLMProvider | None:
    """Return a configured provider, or None if no usable credentials exist."""
    s = get_settings()
    provider = (user_settings.llm_provider if user_settings else "") or s.llm_provider
    model = user_settings.llm_model if user_settings and user_settings.llm_provider else ""
    user_key = decrypt_secret(user_settings.llm_api_key_enc) if user_settings else ""
    key = user_key or _server_key(provider)

    if provider == "ollama":
        from app.services.llm.openai_compat import OpenAICompatProvider

        return OpenAICompatProvider("ollama", key, model, base_url=s.ollama_base_url)
    if not key:
        return None
    if provider == "gemini":
        from app.services.llm.gemini import GeminiProvider

        return GeminiProvider(key, model)
    if provider == "anthropic":
        from app.services.llm.anthropic_provider import AnthropicProvider

        return AnthropicProvider(key, model)
    if provider in ("openai", "groq"):
        from app.services.llm.openai_compat import OpenAICompatProvider

        return OpenAICompatProvider(provider, key, model)
    return None
