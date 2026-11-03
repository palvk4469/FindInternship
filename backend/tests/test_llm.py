import pytest
from pydantic import BaseModel

from app.models import UserSettings
from app.schemas.profile import ExtractionResult
from app.security import encrypt_secret
from app.services.llm import LLMError, get_llm, strict_json_schema
from app.services.llm.base import parse_json_output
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
