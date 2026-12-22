"""Reading JSON objects out of text produced by agents, scripts and the user."""

import json
import math
import re

from aipr.model import JsonObject, JsonValue

MAX_DEPTH = 200
"""How deep a value a run keeps may nest: a run file with a deeper one could not be written, since
writing JSON recurses. Far below what the interpreter's stack allows, and beyond real answers."""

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


def as_count(value: JsonValue) -> int | None:
    """A whole number from 0 up; None for anything else, booleans included."""
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        return None
    return value


def as_cost(value: JsonValue) -> float | None:
    """A number from 0 up as a float; None for anything else."""
    cost = as_number(value)
    return cost if cost is not None and cost >= 0 else None


def as_probability(value: JsonValue) -> float | None:
    """A JSON number from 0 to 1 as a float; None for anything else."""
    number = as_number(value)
    return number if number is not None and 0 <= number <= 1 else None


def answer_value(value: JsonValue) -> JsonValue:
    """The value of an answer object, or the plain value itself."""
    return value["value"] if isinstance(value, dict) and "value" in value else value


def _children(value: JsonValue) -> list[JsonValue]:
    if isinstance(value, dict):
        return list(value.values())
    return value if isinstance(value, list) else []


def _is_shallow(value: JsonValue) -> bool:
    """Whether the value nests at most MAX_DEPTH levels; it does not recurse."""
    level = [value]
    for _ in range(MAX_DEPTH + 1):
        level = [child for each in level for child in _children(each)]
        if not level:
            return True
    return False


def is_json(value: object) -> bool:
    """Whether a value a caller gives comes back from JSON as it was, and a run file can hold it."""
    try:
        read: JsonValue = json.loads(json.dumps(value, allow_nan=False))
    except (TypeError, ValueError, RecursionError):
        return False
    return bool(read == value) and _is_shallow(read)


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


def parse_kept_object(text: str) -> JsonObject | None:
    """The JSON object in `text` that a run is to keep; None also when it nests too deep."""
    parsed = parse_object(text)
    return parsed if parsed is not None and _is_shallow(parsed) else None


def parse_agent_answer(text: str) -> JsonObject | None:
    """Parse an agent answer, unwrapping the `claude -p --output-format json` envelope."""
    answer = parse_kept_object(text)
    if answer is None:
        return None
    inner = answer.get("result")
    if answer.get("type") == "result" and isinstance(inner, str):
        return parse_kept_object(inner)
    return answer
