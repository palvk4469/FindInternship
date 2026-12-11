"""Pick an LLM provider for a user: their own settings first, then the server defaults."""

import contextlib
import logging
import time
import uuid

from pydantic import BaseModel

from app.config import get_settings, llm_fallbacks
from app.models import UserSettings
from app.security import decrypt_secret
from app.services.llm import usage
from app.services.llm.base import (
    LLMBusyError,
    LLMError,
    LLMProvider,
    LLMQuotaError,
    strict_json_schema,
)
from app.services.llm.quota import consume_shared_quota, ensure_shared_quota, used_today

log = logging.getLogger(__name__)

__all__ = [
    "LLMBusyError",
    "LLMError",
    "LLMProvider",
    "LLMQuotaError",
    "for_user",
    "get_llm",
    "get_matching_llm",
    "llm_available",
    "shared_ai_status",
    "strict_json_schema",
]

SHARED_QUOTA_MESSAGE = (
    "Sorry, the shared AI quota is exhausted for now. "
    "Add your own free API key in Settings to keep using AI."
)


# A shared provider that ran out of quota, or whose free hosts are rate-limited, is skipped for a
# while, so students don't wait on a call that is sure to fail before the next provider gets it.
# Per process; quotas reset on their own, so nothing needs to persist.
QUOTA_COOLDOWN_SECONDS = 300
_cooling: dict[str, float] = {}


def _cool(name: str) -> None:
    _cooling[name] = time.monotonic() + QUOTA_COOLDOWN_SECONDS


def _is_cooling(name: str) -> bool:
    return _cooling.get(name, 0.0) > time.monotonic()


class _SharedKey:
    """A provider running on the server's key, shared by everyone without their own. When it is
    busy or out of quota, the server's other providers (LLM_FALLBACK_PROVIDER) are tried in order.
    """

    def __init__(
        self,
        inner: LLMProvider,
        *,
        user_id: uuid.UUID | None = None,
        metered: bool = True,
        fallbacks: list[LLMProvider] | None = None,
    ) -> None:
        self._inner = inner
        self._fallbacks = fallbacks or []
        self._user_id = user_id
        # Background matching has its own per-run and per-day budget, so it isn't metered here.
        self.metered = metered
        self.name = inner.name
        self.model = inner.model

    async def generate_json[T: BaseModel](self, *, system: str, prompt: str, schema: type[T]) -> T:
        if self.metered and self._user_id is not None:
            await ensure_shared_quota(self._user_id)
        chain = [self._inner, *self._fallbacks]
        # Skip providers that just ran out of quota, unless every one of them did.
        ready = [p for p in chain if not _is_cooling(p.name)] or chain
        last: LLMError | None = None
        for i, provider in enumerate(ready):
            try:
                result = await provider.generate_json(system=system, prompt=prompt, schema=schema)
            except LLMError as exc:
                last = exc
                await usage.record(provider.name, _outcome(exc))
                if isinstance(exc, LLMQuotaError | LLMBusyError):
                    _cool(provider.name)
                if i + 1 < len(ready):
                    log.warning("shared %s failed (%s), trying %s",
                                provider.name, exc, ready[i + 1].name)  # fmt: skip
            else:
                await usage.record(provider.name, "ok")
                if self.metered and self._user_id is not None:
                    # Count only answers. A request that raced past the limit still keeps its
                    # answer: the check before the call is what stops the next one.
                    with contextlib.suppress(LLMQuotaError):
                        await consume_shared_quota(self._user_id)
                return result
        assert last is not None
        await usage.record("all", "failed")
        if isinstance(last, LLMQuotaError):
            raise LLMQuotaError(SHARED_QUOTA_MESSAGE) from last
        raise last


def _outcome(exc: LLMError) -> str:
    if isinstance(exc, LLMQuotaError):
        return "quota"
    return "busy" if isinstance(exc, LLMBusyError) else "error"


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


def _using_own_key(user_settings: UserSettings | None) -> bool:
    """The student added their own key or picked their own Ollama: never metered."""
    if user_settings is None:
        return False
    return user_settings.llm_provider == "ollama" or bool(
        decrypt_secret(user_settings.llm_api_key_enc)
    )


async def shared_ai_status(
    user_settings: UserSettings | None, user_id: uuid.UUID
) -> tuple[int, int, bool, bool]:
    """Return `(limit, used, exhausted, using_own_key)`; limit 0 means not metered."""
    own = _using_own_key(user_settings)
    limit = get_settings().shared_ai_daily_limit
    if limit <= 0 or _resolve(user_settings) != "shared":
        return 0, 0, False, own
    used = await used_today(user_id)
    return limit, min(used, limit), used >= limit, False


def _resolve(user_settings: UserSettings | None) -> str:
    """What get_llm would return, without building API clients (about 36 ms of CPU each):
    "own" (the student's key or Ollama), "shared" (the server's key) or "" (none)."""
    s = get_settings()
    chosen = user_settings.llm_provider if user_settings else ""
    provider = chosen or s.llm_provider
    if provider == "ollama":
        return "own"
    if provider not in ("gemini", "openai", "anthropic", "groq", "openrouter"):
        return ""
    if user_settings and decrypt_secret(user_settings.llm_api_key_enc):
        return "own"
    return "shared" if _server_key(provider) else ""


def llm_available(user_settings: UserSettings | None) -> bool:
    """Cheap check for pages that only need to know whether AI is set up."""
    return _resolve(user_settings) != ""


def has_own_llm(user_settings: UserSettings | None) -> bool:
    """Whether the student set up their own AI (a key, or Ollama) rather than the shared key."""
    return _resolve(user_settings) == "own"


def get_llm(
    user_settings: UserSettings | None = None, *, user_id: uuid.UUID | None = None
) -> LLMProvider | None:
    """Return a configured provider, or None if no usable credentials exist."""
    provider = _build_provider(user_settings)
    has_own_key = bool(user_settings and decrypt_secret(user_settings.llm_api_key_enc))
    if provider is None or has_own_key or provider.name == "ollama":
        return provider
    uid = user_id if user_id is not None else (user_settings.user_id if user_settings else None)
    return _SharedKey(provider, user_id=uid, fallbacks=_shared_fallbacks(provider.name))


def _shared_fallbacks(primary: str) -> list[LLMProvider]:
    """The server's other providers, in order, that have a key."""
    out = []
    for name in llm_fallbacks():
        if name in (primary, "ollama"):
            continue
        provider = _build_provider(None, provider_name=name)
        if provider is not None:
            out.append(provider)
    return out


def is_shared(llm: LLMProvider | None) -> bool:
    """Whether this provider runs on the server's shared key."""
    return isinstance(llm, _SharedKey)


def get_matching_llm(
    user_settings: UserSettings | None = None, *, user_id: uuid.UUID | None = None
) -> LLMProvider | None:
    """The provider for scoring matches, which may be limited to students' own keys."""
    llm = get_llm(user_settings, user_id=user_id)
    if isinstance(llm, _SharedKey):
        s = get_settings()
        if not s.shared_ai_matching:
            return None
        llm.metered = False
        # Background scoring can start with another server provider (LLM_MATCHING_PROVIDER), so
        # it doesn't use the per-minute allowance that students' own tailoring waits on.
        first = s.llm_matching_provider
        chain = [llm._inner, *llm._fallbacks]
        if first and first != llm._inner.name:
            preferred = [p for p in chain if p.name == first]
            if not preferred and (built := _build_provider(None, provider_name=first)):
                preferred = [built]
            if preferred:
                llm._inner = preferred[0]
                llm._fallbacks = [p for p in chain if p.name != first]
                llm.name, llm.model = llm._inner.name, llm._inner.model
    return llm


def _own_gemini(user_settings: UserSettings | None) -> bool:
    return bool(
        user_settings
        and user_settings.llm_provider == "gemini"
        and decrypt_secret(user_settings.llm_api_key_enc)
    )


def can_read_scans(user_settings: UserSettings | None) -> bool:
    """Whether a scanned resume can be read: Gemini reads PDF pages, with the student's own key
    or the server's."""
    return _own_gemini(user_settings) or bool(get_settings().gemini_api_key)


async def read_scanned_pdf(
    user_settings: UserSettings | None, user_id: uuid.UUID, data: bytes
) -> str:
    """The text of a scanned resume. The server's key counts against the student's shared
    allowance for today, like any other AI call."""
    own = _own_gemini(user_settings)
    provider = _build_provider(user_settings if own else None, provider_name="gemini")
    transcribe = getattr(provider, "transcribe_pdf", None)
    if transcribe is None:
        raise LLMError("No AI that can read scanned PDFs is set up.")
    if not own:
        await ensure_shared_quota(user_id)
    text: str = await transcribe(data)
    if not own:
        with contextlib.suppress(LLMQuotaError):
            await consume_shared_quota(user_id)
    return text


def for_user(llm: LLMProvider | None, user_id: uuid.UUID) -> LLMProvider | None:
    """Attach the caller's user id to a shared key wrapper without altering `get_llm(settings)`."""
    if isinstance(llm, _SharedKey) and llm._user_id is None:
        llm._user_id = user_id
    return llm


def _build_provider(
    user_settings: UserSettings | None, *, provider_name: str = ""
) -> LLMProvider | None:
    s = get_settings()
    chosen = user_settings.llm_provider if user_settings else ""
    provider = provider_name or chosen or s.llm_provider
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

        if not user_key:
            model = model or s.gemini_model  # the server's own pick for its shared key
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
