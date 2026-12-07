"""Provider-neutral interface for structured (JSON) LLM calls.

Every FindIntern LLM task (fact extraction, matching, tailoring) asks for JSON that matches a
Pydantic model, so providers only need to implement `generate_json`.
"""

import copy
import json
from typing import Any, Protocol

from pydantic import BaseModel, ValidationError

INVALID_OUTPUT = "The AI returned an invalid response. Please try again."


class LLMError(Exception):
    """The provider failed or returned unusable output. Message is safe to show users."""


class LLMQuotaError(LLMError):
    """The provider refused the request because the key's quota or rate limit is used up."""


class LLMBusyError(LLMError):
    """The provider (or the model's host) is rate-limiting everyone for now; the key is fine."""


class LLMProvider(Protocol):
    name: str
    model: str

    async def generate_json[T: BaseModel](
        self, *, system: str, prompt: str, schema: type[T]
    ) -> T: ...


def strict_json_schema(model: type[BaseModel]) -> dict[str, Any]:
    """JSON schema in the strict form structured-output APIs expect.

    Every object gets `additionalProperties: false` and lists all its properties as required
    (fields with defaults stay optional in Python, but the model must always emit them).
    """
    schema = copy.deepcopy(model.model_json_schema())

    def visit(node: Any) -> None:
        if isinstance(node, dict):
            # Strip annotation keywords, but not *properties* that happen to share a name
            # (e.g. Experience.title): property definitions are dicts, annotations aren't.
            for key in ("default", "title", "maxLength", "minLength", "maxItems", "minItems"):
                if key in node and not isinstance(node[key], dict):
                    del node[key]
            if node.get("type") == "object" and "properties" in node:
                node["additionalProperties"] = False
                node["required"] = list(node["properties"])
            for value in node.values():
                visit(value)
        elif isinstance(node, list):
            for item in node:
                visit(item)

    visit(schema)
    return schema


def parse_json_output[T: BaseModel](text: str, schema: type[T]) -> T:
    text = text.strip()
    if text.startswith("```"):
        text = text.strip("`")
        text = text.removeprefix("json").strip()
    try:
        return schema.model_validate(json.loads(text))
    except (json.JSONDecodeError, ValidationError) as exc:
        raise LLMError(INVALID_OUTPUT) from exc
