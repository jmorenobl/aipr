"""Reading JSON objects out of text produced by agents, scripts and the user."""

import json
import re

from aipr.model import JsonObject, JsonValue

_CODE_BLOCK = re.compile(r"```[A-Za-z0-9_-]*[ \t]*\n(.*?)\n?```", re.DOTALL)


def _load_object(text: str) -> JsonObject | None:
    try:
        value: JsonValue = json.loads(text)
    except json.JSONDecodeError:
        return None
    return value if isinstance(value, dict) else None


def parse_object(text: str) -> JsonObject | None:
    """The JSON object in `text` (or in its markdown code block), else None."""
    parsed = _load_object(text)
    if parsed is not None:
        return parsed
    for block in _CODE_BLOCK.findall(text):
        parsed = _load_object(block)
        if parsed is not None:
            return parsed
    return None


def parse_agent_answer(text: str) -> JsonObject | None:
    """Parse an agent answer, unwrapping the `claude -p --output-format json` envelope."""
    answer = parse_object(text)
    if answer is None:
        return None
    inner = answer.get("result")
    if answer.get("type") == "result" and isinstance(inner, str):
        return parse_object(inner)
    return answer
