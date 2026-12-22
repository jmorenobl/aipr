"""Reading what a `claude -p --output-format json` envelope reports about its call."""

from aipr.jsonio import as_number, parse_object
from aipr.model import JsonObject
from aipr.ports import Usage


def _count(usage: JsonObject, key: str) -> int | None:
    """A token count, or None when the envelope gives no whole number from 0 up."""
    value = usage.get(key)
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        return None
    return value


def _cost(envelope: JsonObject) -> float | None:
    cost = as_number(envelope.get("total_cost_usd"))
    return cost if cost is not None and cost >= 0 else None


def usage_of(text: str) -> Usage | None:
    """The usage an envelope reports, or None when the text is none or measures nothing."""
    envelope = parse_object(text)
    if envelope is None or envelope.get("type") != "result":
        return None
    usage = envelope.get("usage")
    if not isinstance(usage, dict):
        return None
    found = Usage(
        input_tokens=_count(usage, "input_tokens"),
        output_tokens=_count(usage, "output_tokens"),
        cache_read_input_tokens=_count(usage, "cache_read_input_tokens"),
        cache_creation_input_tokens=_count(usage, "cache_creation_input_tokens"),
        cost_usd=_cost(envelope),
    )
    return None if found == Usage() else found
