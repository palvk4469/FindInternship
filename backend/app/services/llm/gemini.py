import asyncio
import logging

from google import genai
from google.genai import errors, types
from pydantic import BaseModel

from app.db import release_idle_connection
from app.services.llm.base import LLMError, LLMQuotaError, parse_json_output, strict_json_schema

log = logging.getLogger(__name__)

# Google retires model names (the "-latest" aliases and 2.5 are gone for new keys), so pin
# current ones and fall back to the lite model when the main one is busy or not found.
DEFAULT_MODEL = "gemini-3.5-flash"
FALLBACK_MODEL = "gemini-3.5-flash-lite"
RETRY_DELAYS = (2.0, 5.0)  # seconds; Google's "high demand" errors usually pass quickly
BUSY_CODES = {500, 502, 503, 504}
# A model under heavy demand can also just hang. Give each attempt this long, then go to the
# lite model (or fail, so the next shared provider can answer) instead of keeping a student waiting.
REQUEST_TIMEOUT = 45.0
QUOTA_MESSAGE = "Your Gemini key's quota is used up for now. Try again later or use another key."
# A scanned resume has no text to read, but Gemini can read the pages themselves.
TRANSCRIBE_PROMPT = (
    "This PDF is a scanned resume. Copy all of its text exactly as written, in reading order, "
    "keeping each line on its own line. Don't add, correct, summarise or translate anything. "
    "Reply with the plain text only."
)
TRANSCRIBE_TIMEOUT = 90.0


class GeminiProvider:
    name = "gemini"

    def __init__(self, api_key: str, model: str = "") -> None:
        self.model = model or DEFAULT_MODEL
        self._client = genai.Client(api_key=api_key)

    async def generate_json[T: BaseModel](self, *, system: str, prompt: str, schema: type[T]) -> T:
        await release_idle_connection()  # the call can take a minute
        config = types.GenerateContentConfig(
            system_instruction=system,
            response_mime_type="application/json",
            response_json_schema=strict_json_schema(schema),
        )
        models = [self.model] * (len(RETRY_DELAYS) + 1)
        if self.model == DEFAULT_MODEL:
            models.append(FALLBACK_MODEL)
        attempt = 0
        while attempt < len(models):
            model = models[attempt]
            try:
                response = await asyncio.wait_for(
                    self._client.aio.models.generate_content(
                        model=model, contents=prompt, config=config
                    ),
                    REQUEST_TIMEOUT,
                )
                break
            except TimeoutError as exc:
                if model == models[-1]:
                    raise LLMError("Gemini didn't answer in time. Try again shortly.") from exc
                log.warning("Gemini %s didn't answer in time, using %s", model, models[-1])
                attempt = len(models) - 1
            except errors.APIError as exc:
                if exc.code == 429:
                    raise LLMQuotaError(QUOTA_MESSAGE) from exc
                if exc.code == 404 and model != models[-1]:
                    log.warning("Gemini model %s not found, using %s", model, models[-1])
                    attempt = len(models) - 1
                    continue
                if exc.code not in BUSY_CODES or attempt == len(models) - 1:
                    raise LLMError(f"Gemini request failed ({exc.code}): {exc.message}") from exc
                log.info("Gemini %s busy (%s), trying again", model, exc.code)
                if attempt < len(RETRY_DELAYS):
                    await asyncio.sleep(RETRY_DELAYS[attempt])
                attempt += 1
        if not response.text:
            raise LLMError("Gemini returned an empty response (it may have been blocked).")
        return parse_json_output(response.text, schema)

    async def transcribe_pdf(self, data: bytes) -> str:
        """The text of a PDF made of images (a scanned resume), copied as written."""
        await release_idle_connection()
        contents = types.Content(
            role="user",
            parts=[
                types.Part.from_bytes(data=data, mime_type="application/pdf"),
                types.Part.from_text(text=TRANSCRIBE_PROMPT),
            ],
        )
        try:
            response = await asyncio.wait_for(
                self._client.aio.models.generate_content(model=self.model, contents=contents),
                TRANSCRIBE_TIMEOUT,
            )
        except TimeoutError as exc:
            raise LLMError("Gemini didn't finish reading the scan in time.") from exc
        except errors.APIError as exc:
            if exc.code == 429:
                raise LLMQuotaError(QUOTA_MESSAGE) from exc
            raise LLMError(f"Gemini couldn't read the scan ({exc.code}): {exc.message}") from exc
        return (response.text or "").strip()
