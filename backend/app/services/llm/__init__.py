"""Pick an LLM provider for a user: their own settings first, then the server defaults."""

from pydantic import BaseModel

from app.config import get_settings
from app.models import UserSettings
from app.security import decrypt_secret
from app.services.llm.base import LLMError, LLMProvider, LLMQuotaError, strict_json_schema

__all__ = [
    "LLMError",
    "LLMProvider",
    "LLMQuotaError",
    "get_llm",
    "get_matching_llm",
    "strict_json_schema",
]

SHARED_QUOTA_MESSAGE = (
    "Sorry, the shared AI quota is exhausted for now. "
    "Add your own free API key in Settings to keep using AI."
)


class _SharedKey:
    """A provider running on the server's key, shared by everyone without their own."""

    def __init__(self, inner: LLMProvider) -> None:
        self._inner = inner
        self.name = inner.name
        self.model = inner.model

    async def generate_json[T: BaseModel](self, *, system: str, prompt: str, schema: type[T]) -> T:
        try:
            return await self._inner.generate_json(system=system, prompt=prompt, schema=schema)
        except LLMQuotaError as exc:
            raise LLMQuotaError(SHARED_QUOTA_MESSAGE) from exc


def _server_key(provider: str) -> str:
    s = get_settings()
    return {
        "gemini": s.gemini_api_key,
        "openai": s.openai_api_key,
        "anthropic": s.anthropic_api_key,
        "groq": s.groq_api_key,
        "openrouter": s.openrouter_api_key,
        "ollama": "",
    }.get(provider, "")


def get_llm(user_settings: UserSettings | None = None) -> LLMProvider | None:
    """Return a configured provider, or None if no usable credentials exist."""
    provider = _build_provider(user_settings)
    has_own_key = bool(user_settings and decrypt_secret(user_settings.llm_api_key_enc))
    if provider is None or has_own_key or provider.name == "ollama":
        return provider
    return _SharedKey(provider)


def get_matching_llm(user_settings: UserSettings | None = None) -> LLMProvider | None:
    """The provider for scoring matches, which may be limited to students' own keys."""
    llm = get_llm(user_settings)
    if isinstance(llm, _SharedKey) and not get_settings().shared_ai_matching:
        return None
    return llm


def _build_provider(user_settings: UserSettings | None) -> LLMProvider | None:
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
    if provider == "openrouter" and not model:
        model = s.openrouter_model
    if provider in ("openai", "groq", "openrouter"):
        from app.services.llm.openai_compat import OpenAICompatProvider

        return OpenAICompatProvider(provider, key, model)
    return None
