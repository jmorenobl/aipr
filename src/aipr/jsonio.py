"""Reading JSON objects out of text produced by agents, scripts and the user."""

import json

from aipr.model import JsonObject, JsonValue


def parse_object(text: str) -> JsonObject | None:
    """The JSON object in `text`, or None when it is not a JSON object."""
    try:
        value: JsonValue = json.loads(text)
    except json.JSONDecodeError:
        return None
    return value if isinstance(value, dict) else None


def parse_agent_answer(text: str) -> JsonObject | None:
    """Parse an agent answer, unwrapping the `claude -p --output-format json` envelope."""
    answer = parse_object(text)
    if answer is None:
        return None
    inner = answer.get("result")
    if answer.get("type") == "result" and isinstance(inner, str):
        return parse_object(inner)
    return answer
