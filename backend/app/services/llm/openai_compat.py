"""OpenAI and OpenAI-compatible APIs (Groq, OpenRouter, Ollama)."""

import json
import logging

import openai
from pydantic import BaseModel

from app.db import release_idle_connection
from app.services.llm.base import (
    INVALID_OUTPUT,
    LLMBusyError,
    LLMError,
    LLMQuotaError,
    parse_json_output,
    strict_json_schema,
)

log = logging.getLogger(__name__)

DEFAULT_MODELS = {
    "openai": "gpt-5-mini",
    "groq": "openai/gpt-oss-120b",  # Llama 3.3 70B was retired from Groq
    "ollama": "llama3.2",
    "openrouter": "openrouter/free",
}
BASE_URLS = {
    "groq": "https://api.groq.com/openai/v1",
    "openrouter": "https://openrouter.ai/api/v1",
}
OPENROUTER_FALLBACK = "openrouter/free"  # picks any free model that's available right now


def _daily_limit(exc: openai.APIStatusError) -> bool:
    """OpenRouter says "free-models-per-day" when the key itself has run out."""
    return "per-day" in f"{exc.message} {exc.body}"


class OpenAICompatProvider:
    def __init__(self, name: str, api_key: str, model: str = "", base_url: str = "") -> None:
        self.name = name
        self.model = model or DEFAULT_MODELS[name]
        if name == "ollama":
            base_url = base_url.rstrip("/") + "/v1"
            api_key = api_key or "ollama"  # Ollama ignores the key but the SDK requires one
        # The SDK retries 429s itself, waiting as long as the server asks. OpenRouter's free
        # hosts can stay rate-limited for minutes, so fail at once and let the next provider in the
        # chain answer instead of keeping a student waiting.
        self._client = openai.AsyncOpenAI(
            api_key=api_key,
            base_url=base_url or BASE_URLS.get(name),
            timeout=120,
            max_retries=0 if name == "openrouter" else 2,
        )

    def _extra_body(self) -> dict[str, object] | None:
        if self.name != "openrouter":
            return None
        # Resumes hold personal details, so only use hosts that don't store or train on requests.
        body: dict[str, object] = {"provider": {"data_collection": "deny"}}
        if self.model != OPENROUTER_FALLBACK:
            body["models"] = [self.model, OPENROUTER_FALLBACK]
        return body

    async def generate_json[T: BaseModel](self, *, system: str, prompt: str, schema: type[T]) -> T:
        await release_idle_connection()  # the call can take a minute
        # Free models sometimes return unusable output, such as the schema instead of the data.
        try:
            return parse_json_output(await self._complete(system, prompt, schema), schema)
        except LLMError as exc:
            if str(exc) != INVALID_OUTPUT:
                raise
            log.info("%s returned unusable output, trying once more", self.model)
        return parse_json_output(await self._complete(system, prompt, schema), schema)

    async def _complete(self, system: str, prompt: str, schema: type[BaseModel]) -> str:
        json_schema = strict_json_schema(schema)
        if self.name == "openai":
            response_format: dict[str, object] = {
                "type": "json_schema",
                "json_schema": {"name": schema.__name__, "schema": json_schema, "strict": True},
            }
        else:
            # Groq/OpenRouter/Ollama models vary in strict-schema support; JSON mode + schema in
            # prompt works everywhere, and the result is validated below either way.
            response_format = {"type": "json_object"}
            system = (
                f"{system}\n\nRespond with one JSON object holding the actual data. It must "
                "match this schema, but never repeat the schema itself in your answer:\n"
                f"{json.dumps(json_schema)}"
            )
        try:
            response = await self._client.chat.completions.create(  # type: ignore[call-overload]
                model=self.model,
                messages=[
                    {"role": "system", "content": system},
                    {"role": "user", "content": prompt},
                ],
                response_format=response_format,
                extra_body=self._extra_body(),
            )
        except openai.APIStatusError as exc:
            if self.name == "openrouter" and exc.status_code == 429 and not _daily_limit(exc):
                # The model's host is busy; the key's own quota is fine.
                raise LLMBusyError(
                    "The free AI models are busy right now. Try again shortly."
                ) from exc
            if exc.status_code in (402, 429):
                raise LLMQuotaError(
                    f"Your {self.name} key's quota is used up for now. "
                    "Try again later or use another key."
                ) from exc
            raise LLMError(f"{self.name} request failed ({exc.status_code}).") from exc
        except openai.APIConnectionError as exc:
            raise LLMError(f"Could not reach {self.name}. Is it running and reachable?") from exc
        if not response.choices:  # OpenRouter reports some host failures this way
            raise LLMError(f"{self.name} returned no answer. Please try again.")
        choice = response.choices[0]
        if getattr(choice.message, "refusal", None):
            raise LLMError(f"{self.name} declined the request.")
        return choice.message.content or ""
