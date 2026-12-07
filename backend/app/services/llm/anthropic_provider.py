import anthropic
from pydantic import BaseModel

from app.db import release_idle_connection
from app.services.llm.base import LLMError, LLMQuotaError, parse_json_output, strict_json_schema

DEFAULT_MODEL = "claude-opus-5-5"


class AnthropicProvider:
    name = "anthropic"

    def __init__(self, api_key: str, model: str = "") -> None:
        self.model = model or DEFAULT_MODEL
        self._client = anthropic.AsyncAnthropic(api_key=api_key)

    async def generate_json[T: BaseModel](self, *, system: str, prompt: str, schema: type[T]) -> T:
        await release_idle_connection()  # the call can take a minute
        try:
            response = await self._client.beta.messages.create(
                model=self.model,
                max_tokens=16000,
                system=system,
                messages=[{"role": "user", "content": prompt}],
                output_config={
                    "effort": "medium",
                    "format": {"type": "json_schema", "schema": strict_json_schema(schema)},
                },
                # If the model declines, the API retries on a suitable fallback model.
                betas=["server-side-fallback-2026-07-01"],
                fallbacks="default",
            )
        except anthropic.RateLimitError as exc:
            raise LLMQuotaError(
                "Your Anthropic key's quota is used up for now. Try again later."
            ) from exc
        except anthropic.APIStatusError as exc:
            raise LLMError(f"Anthropic request failed ({exc.status_code}).") from exc
        except anthropic.APIConnectionError as exc:
            raise LLMError("Could not reach the Anthropic API.") from exc
        if response.stop_reason == "refusal":
            raise LLMError("The AI declined this request.")
        if response.stop_reason == "max_tokens":
            raise LLMError("The AI response was too long and got cut off.")
        text = next((b.text for b in response.content if b.type == "text"), "")
        return parse_json_output(text, schema)
