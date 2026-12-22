"""Reading JSON objects out of text produced by agents, scripts and the user."""

import json
import math
import re

from aipr.model import JsonObject, JsonValue

_CODE_BLOCK = re.compile(r"```[A-Za-z0-9_-]*[ \t]*\n(.*?)\n?```", re.DOTALL)


def as_number(value: JsonValue) -> float | None:
    """A JSON number as a float; None for anything else, booleans and huge integers included."""
    if isinstance(value, bool) or not isinstance(value, int | float):
        return None
    try:
        number = float(value)
    except OverflowError:
        return None
    return number if math.isfinite(number) else None


def as_probability(value: JsonValue) -> float | None:
    """A JSON number from 0 to 1 as a float; None for anything else."""
    number = as_number(value)
    return number if number is not None and 0 <= number <= 1 else None


def answer_value(value: JsonValue) -> JsonValue:
    """The value of an answer object, or the plain value itself."""
    return value["value"] if isinstance(value, dict) and "value" in value else value


def is_json(value: object) -> bool:
    """Whether a value a caller gives as JSON comes back from JSON as it was."""
    try:
        return bool(json.loads(json.dumps(value, allow_nan=False)) == value)
    except (TypeError, ValueError, RecursionError):
        return False


def _reject_constant(name: str) -> JsonValue:
    raise ValueError(f"{name} is not JSON")


def _finite_float(text: str) -> float:
    number = float(text)
    if not math.isfinite(number):
        raise ValueError(f"{text} does not fit a float")
    return number


def _load_object(text: str) -> JsonObject | None:
    try:
        value: JsonValue = json.loads(
            text, parse_constant=_reject_constant, parse_float=_finite_float
        )
    except (ValueError, RecursionError):  # nested too deep to read is not an answer either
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
