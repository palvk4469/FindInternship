"""OpenAI and OpenAI-compatible APIs (Groq, Ollama)."""

import json

import openai
from pydantic import BaseModel

from app.services.llm.base import LLMError, LLMQuotaError, parse_json_output, strict_json_schema

DEFAULT_MODELS = {
    "openai": "gpt-5-mini",
    "groq": "llama-3.3-70b-versatile",
    "ollama": "llama3.2",
}
BASE_URLS = {"groq": "https://api.groq.com/openai/v1"}


class OpenAICompatProvider:
    def __init__(self, name: str, api_key: str, model: str = "", base_url: str = "") -> None:
        self.name = name
        self.model = model or DEFAULT_MODELS[name]
        if name == "ollama":
            base_url = base_url.rstrip("/") + "/v1"
            api_key = api_key or "ollama"  # Ollama ignores the key but the SDK requires one
        self._client = openai.AsyncOpenAI(
            api_key=api_key, base_url=base_url or BASE_URLS.get(name), timeout=120
        )

    async def generate_json[T: BaseModel](self, *, system: str, prompt: str, schema: type[T]) -> T:
        json_schema = strict_json_schema(schema)
        if self.name == "openai":
            response_format: dict[str, object] = {
                "type": "json_schema",
                "json_schema": {"name": schema.__name__, "schema": json_schema, "strict": True},
            }
        else:
            # Groq/Ollama models vary in strict-schema support; JSON mode + schema in prompt
            # works everywhere, and the result is validated below either way.
            response_format = {"type": "json_object"}
            system = (
                f"{system}\n\nRespond with JSON matching this schema:\n{json.dumps(json_schema)}"
            )
        try:
            response = await self._client.chat.completions.create(  # type: ignore[call-overload]
                model=self.model,
                messages=[
                    {"role": "system", "content": system},
                    {"role": "user", "content": prompt},
                ],
                response_format=response_format,
            )
        except openai.APIStatusError as exc:
            if exc.status_code == 429:
                raise LLMQuotaError(
                    f"Your {self.name} key's quota is used up for now. "
                    "Try again later or use another key."
                ) from exc
            raise LLMError(f"{self.name} request failed ({exc.status_code}).") from exc
        except openai.APIConnectionError as exc:
            raise LLMError(f"Could not reach {self.name}. Is it running and reachable?") from exc
        choice = response.choices[0]
        if getattr(choice.message, "refusal", None):
            raise LLMError(f"{self.name} declined the request.")
        return parse_json_output(choice.message.content or "", schema)
