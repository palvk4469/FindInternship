import uuid

import pytest
from pydantic import BaseModel

from app.config import get_settings
from app.models import UserSettings
from app.schemas.profile import ExtractionResult
from app.security import encrypt_secret
from app.services import llm as llm_module
from app.services.llm import (
    LLMError,
    LLMQuotaError,
    get_llm,
    get_matching_llm,
    shared_ai_status,
    strict_json_schema,
    usage,
)
from app.services.llm.base import parse_json_output
from app.services.llm.quota import reset_for_tests
from app.services.resume.extract import extract_facts


class Item(BaseModel):
    title: str
    tags: list[str] = []


def test_strict_schema_keeps_fields_named_like_keywords() -> None:
    schema = strict_json_schema(ExtractionResult)
    exp = schema["$defs"]["Experience"]
    assert "title" in exp["properties"] and "title" in exp["required"]
    assert exp["additionalProperties"] is False
    assert set(exp["required"]) == set(exp["properties"])
    assert "default" not in str(strict_json_schema(Item))


def test_parse_json_output() -> None:
    assert parse_json_output('```json\n{"title": "x"}\n```', Item).title == "x"
    with pytest.raises(LLMError):
        parse_json_output("not json", Item)
    with pytest.raises(LLMError):
        parse_json_output('{"tags": []}', Item)


def test_provider_selection(monkeypatch: pytest.MonkeyPatch) -> None:
    assert get_llm(None) is None  # no keys anywhere
    row = UserSettings(llm_provider="anthropic", llm_model="", llm_api_key_enc=encrypt_secret("k"))
    llm = get_llm(row)
    assert llm is not None and llm.name == "anthropic" and llm.model == "claude-opus-5-5"
    row = UserSettings(llm_provider="groq", llm_model="m", llm_api_key_enc=encrypt_secret("k"))
    llm = get_llm(row)
    assert llm is not None and (llm.name, llm.model) == ("groq", "m")
    ollama = get_llm(UserSettings(llm_provider="ollama", llm_model="", llm_api_key_enc=""))
    assert ollama is not None and ollama.name == "ollama"


class FakeLLM:
    name = "fake"
    model = "fake-1"

    def __init__(self) -> None:
        self.prompts: list[str] = []

    async def generate_json[T: BaseModel](self, *, system: str, prompt: str, schema: type[T]) -> T:
        self.prompts.append(prompt)
        return schema.model_validate(
            {"contact": {"full_name": "Asha"}, "facts": {"skills": ["Python"]}}
        )


async def test_extract_uses_llm_when_available() -> None:
    fake = FakeLLM()
    result, method = await extract_facts("Asha\nPython developer", fake)
    assert method == "llm:fake" and result.facts.skills == ["Python"]
    assert "<resume>" in fake.prompts[0]


async def test_shared_ai_daily_quota_and_own_key_bypass(monkeypatch: pytest.MonkeyPatch) -> None:
    reset_for_tests()
    uid = uuid.uuid4()
    monkeypatch.setenv("GEMINI_API_KEY", "shared-server-key")
    monkeypatch.setenv("SHARED_AI_DAILY_LIMIT", "2")
    get_settings.cache_clear()
    try:
        shared = get_llm(None, user_id=uid)
        assert shared is not None
        monkeypatch.setattr(shared, "_inner", FakeLLM())

        await shared.generate_json(system="s", prompt="p1", schema=ExtractionResult)
        await shared.generate_json(system="s", prompt="p2", schema=ExtractionResult)

        limit_val, used_val, exhausted, own = await shared_ai_status(None, uid)
        assert (limit_val, used_val, exhausted, own) == (2, 2, True, False)

        with pytest.raises(LLMQuotaError, match="2 minutes"):
            await shared.generate_json(system="s", prompt="p3", schema=ExtractionResult)

        # Background matching has its own budget and never uses up the student's daily calls.
        row = UserSettings(user_id=uid, llm_provider="", llm_model="", llm_api_key_enc="")
        matching = get_matching_llm(row)
        assert matching is not None
        monkeypatch.setattr(matching, "_inner", FakeLLM())
        await matching.generate_json(system="s", prompt="p4", schema=ExtractionResult)

        # Adding your own key bypasses the shared daily cap completely.
        own_row = UserSettings(
            user_id=uid,
            llm_provider="gemini",
            llm_model="",
            llm_api_key_enc=encrypt_secret("user-own-key"),
        )
        own_llm = get_llm(own_row, user_id=uid)
        assert own_llm is not None and not hasattr(own_llm, "_inner")
        _, _, exhausted_own, is_own = await shared_ai_status(own_row, uid)
        assert exhausted_own is False and is_own is True
    finally:
        get_settings.cache_clear()


class _Failing:
    name = "gemini"
    model = "m"

    def __init__(self, exc: Exception) -> None:
        self.exc = exc

    async def generate_json(self, **_: object) -> BaseModel:
        raise self.exc


async def test_shared_key_falls_back_to_second_provider(monkeypatch: pytest.MonkeyPatch) -> None:
    reset_for_tests()
    monkeypatch.setenv("GEMINI_API_KEY", "shared-server-key")
    monkeypatch.setenv("GROQ_API_KEY", "shared-groq-key")
    monkeypatch.setenv("LLM_FALLBACK_PROVIDER", "groq")
    get_settings.cache_clear()
    monkeypatch.setattr(llm_module, "_cooling", {})
    try:
        shared = get_llm(None, user_id=uuid.uuid4())
        assert shared is not None
        assert [p.name for p in shared._fallbacks] == ["groq"]  # type: ignore[union-attr]
        monkeypatch.setattr(shared, "_inner", _Failing(LLMQuotaError("gemini quota")))
        monkeypatch.setattr(shared, "_fallbacks", [FakeLLM()])
        result = await shared.generate_json(system="s", prompt="p", schema=ExtractionResult)
        assert isinstance(result, ExtractionResult)

        # Both out of quota: the student sees the shared-quota message.
        monkeypatch.setattr(shared, "_fallbacks", [_Failing(LLMQuotaError("groq quota"))])
        with pytest.raises(LLMQuotaError, match="shared AI quota"):
            await shared.generate_json(system="s", prompt="p", schema=ExtractionResult)

        # Outages across every shared provider don't burn the student's daily allowance.
        uid2 = uuid.uuid4()
        monkeypatch.setenv("SHARED_AI_DAILY_LIMIT", "2")
        get_settings.cache_clear()
        shared2 = get_llm(None, user_id=uid2)
        assert shared2 is not None
        monkeypatch.setattr(shared2, "_inner", _Failing(LLMError("upstream down")))
        monkeypatch.setattr(shared2, "_fallbacks", [_Failing(LLMError("also down"))])
        with pytest.raises(LLMError):
            await shared2.generate_json(system="s", prompt="p", schema=ExtractionResult)
        assert (await shared_ai_status(None, uid2))[1] == 0

        # Students' own keys never fall back to the server's.
        own_row = UserSettings(
            user_id=uuid.uuid4(),
            llm_provider="gemini",
            llm_model="",
            llm_api_key_enc=encrypt_secret("user-own-key"),
        )
        assert not hasattr(get_llm(own_row), "_fallbacks")
    finally:
        get_settings.cache_clear()


class _Named:
    """A fake provider that answers, or fails with a quota error, and counts its calls."""

    def __init__(self, name: str, *, quota: bool = False) -> None:
        self.name, self.model, self.quota, self.calls = name, "m", quota, 0

    async def generate_json(self, **_: object) -> BaseModel:
        self.calls += 1
        if self.quota:
            raise LLMQuotaError(f"{self.name} quota")
        return await FakeLLM().generate_json(system="s", prompt="p", schema=ExtractionResult)


async def test_shared_key_tries_every_server_provider_and_rests_spent_ones(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    reset_for_tests()
    for var in ("GROQ_API_KEY", "GEMINI_API_KEY", "OPENROUTER_API_KEY"):
        monkeypatch.setenv(var, "shared-key")
    monkeypatch.setenv("LLM_PROVIDER", "groq")
    monkeypatch.setenv("OPENROUTER_MODEL", "some/model:free")
    monkeypatch.setenv("LLM_FALLBACK_PROVIDER", "gemini, openrouter, groq")
    get_settings.cache_clear()
    monkeypatch.setattr(llm_module, "_cooling", {})
    try:
        shared = get_llm(None, user_id=uuid.uuid4())
        assert shared is not None
        names = [p.name for p in shared._fallbacks]  # type: ignore[union-attr]
        assert names == ["gemini", "openrouter"]
        groq, gemini, openrouter = (_Named("groq", quota=True), _Named("gemini", quota=True),
                                    _Named("openrouter"))  # fmt: skip
        monkeypatch.setattr(shared, "_inner", groq)
        monkeypatch.setattr(shared, "_fallbacks", [gemini, openrouter])
        usage.reset_for_tests()
        for _ in range(2):
            await shared.generate_json(system="s", prompt="p", schema=ExtractionResult)
        # The spent providers were tried once, then skipped while they rest.
        assert (groq.calls, gemini.calls, openrouter.calls) == (1, 1, 2)
        # The admin page counts each provider's outcomes, and calls where all failed.
        today = (await usage.summary())["today"]
        assert today == {"groq": {"quota": 1}, "gemini": {"quota": 1}, "openrouter": {"ok": 2}}
        monkeypatch.setattr(shared, "_fallbacks", [_Named("gemini", quota=True)])
        monkeypatch.setattr(llm_module, "_cooling", {})
        with pytest.raises(LLMQuotaError):
            await shared.generate_json(system="s", prompt="p", schema=ExtractionResult)
        assert (await usage.summary())["today"]["all"] == {"failed": 1}
    finally:
        get_settings.cache_clear()


def test_unknown_fallback_provider_is_refused(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("LLM_FALLBACK_PROVIDER", "gemini,chatgpt")
    get_settings.cache_clear()
    try:
        with pytest.raises(ValueError, match="chatgpt"):
            get_settings()
    finally:
        monkeypatch.delenv("LLM_FALLBACK_PROVIDER")
        get_settings.cache_clear()


async def test_no_fallback_keeps_errors_as_they_were(monkeypatch: pytest.MonkeyPatch) -> None:
    reset_for_tests()
    monkeypatch.setenv("GEMINI_API_KEY", "shared-server-key")
    get_settings.cache_clear()
    try:
        shared = get_llm(None, user_id=uuid.uuid4())
        assert shared is not None
        monkeypatch.setattr(shared, "_inner", _Failing(LLMError("busy")))
        with pytest.raises(LLMError, match="busy"):
            await shared.generate_json(system="s", prompt="p", schema=ExtractionResult)
    finally:
        get_settings.cache_clear()


@pytest.mark.parametrize(
    ("server_key", "provider", "own_key", "expected", "own"),
    [
        ("", "", "", False, False),  # nothing configured
        ("srv", "", "", True, False),  # server's shared key
        ("", "gemini", "mine", True, True),  # the student's own key
        ("", "ollama", "", True, True),  # the student's own Ollama
        ("srv", "openai", "", False, False),  # server key is for Gemini, student picked OpenAI
    ],
)
def test_llm_available_matches_get_llm(
    monkeypatch: pytest.MonkeyPatch,
    server_key: str,
    provider: str,
    own_key: str,
    expected: bool,
    own: bool,
) -> None:
    from app.services.llm import has_own_llm, llm_available

    monkeypatch.setenv("LLM_PROVIDER", "gemini")
    monkeypatch.setenv("GEMINI_API_KEY", server_key)
    get_settings.cache_clear()
    try:
        row = UserSettings(
            user_id=uuid.uuid4(),
            llm_provider=provider,
            llm_model="",
            llm_api_key_enc=encrypt_secret(own_key) if own_key else "",
        )
        assert llm_available(row) is expected
        assert (get_llm(row) is not None) is expected
        assert has_own_llm(row) is own
    finally:
        get_settings.cache_clear()


async def test_busy_openrouter_rests_and_matching_can_start_elsewhere(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from app.services.llm import LLMBusyError

    reset_for_tests()
    for var in ("GROQ_API_KEY", "GEMINI_API_KEY", "OPENROUTER_API_KEY"):
        monkeypatch.setenv(var, "shared-key")
    monkeypatch.setenv("LLM_PROVIDER", "groq")
    monkeypatch.setenv("LLM_FALLBACK_PROVIDER", "openrouter,gemini")
    monkeypatch.setenv("LLM_MATCHING_PROVIDER", "gemini")
    monkeypatch.setenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
    get_settings.cache_clear()
    monkeypatch.setattr(llm_module, "_cooling", {})
    try:
        # Background scoring starts with Gemini (the server's chosen model), then the rest.
        matching = get_matching_llm(None)
        assert matching is not None and matching.name == "gemini"
        assert matching.model == "gemini-3.5-flash-lite"
        assert [p.name for p in matching._fallbacks] == ["groq", "openrouter"]  # type: ignore[attr-defined]
        # Students' requests still start with LLM_PROVIDER.
        shared = get_llm(None, user_id=uuid.uuid4())
        assert shared is not None and shared.name == "groq"

        class Busy(_Named):
            async def generate_json(self, **_: object) -> BaseModel:
                self.calls += 1
                raise LLMBusyError("busy upstream")

        groq, openrouter, gemini = _Named("groq", quota=True), Busy("openrouter"), _Named("gemini")
        monkeypatch.setattr(shared, "_inner", groq)
        monkeypatch.setattr(shared, "_fallbacks", [openrouter, gemini])
        for _ in range(2):
            await shared.generate_json(system="s", prompt="p", schema=ExtractionResult)
        assert (groq.calls, openrouter.calls, gemini.calls) == (1, 1, 2)  # busy one rests too
    finally:
        get_settings.cache_clear()
