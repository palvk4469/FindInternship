from google import genai
from google.genai import errors, types
from pydantic import BaseModel

from app.services.llm.base import LLMError, LLMQuotaError, parse_json_output, strict_json_schema

DEFAULT_MODEL = "gemini-flash-latest"
QUOTA_MESSAGE = "Your Gemini key's quota is used up for now. Try again later or use another key."


class GeminiProvider:
    name = "gemini"

    def __init__(self, api_key: str, model: str = "") -> None:
        self.model = model or DEFAULT_MODEL
        self._client = genai.Client(api_key=api_key)

    async def generate_json[T: BaseModel](self, *, system: str, prompt: str, schema: type[T]) -> T:
        try:
            response = await self._client.aio.models.generate_content(
                model=self.model,
                contents=prompt,
                config=types.GenerateContentConfig(
                    system_instruction=system,
                    response_mime_type="application/json",
                    response_json_schema=strict_json_schema(schema),
                ),
            )
        except errors.APIError as exc:
            if exc.code == 429:
                raise LLMQuotaError(QUOTA_MESSAGE) from exc
            raise LLMError(f"Gemini request failed ({exc.code}): {exc.message}") from exc
        if not response.text:
            raise LLMError("Gemini returned an empty response (it may have been blocked).")
        return parse_json_output(response.text, schema)
