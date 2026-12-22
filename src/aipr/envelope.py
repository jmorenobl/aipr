"""Reading what a `claude -p --output-format json` envelope reports about its call."""

from aipr.jsonio import as_number, parse_object
from aipr.model import JsonObject
from aipr.ports import Usage


def _whole(usage: JsonObject, key: str) -> int:
    value = usage.get(key)
    return value if isinstance(value, int) and not isinstance(value, bool) else 0


def usage_of(text: str) -> Usage | None:
    """The usage an envelope reports, or None when the text is no envelope with a usage object."""
    envelope = parse_object(text)
    if envelope is None or envelope.get("type") != "result":
        return None
    usage = envelope.get("usage")
    if not isinstance(usage, dict):
        return None
    return Usage(
        input_tokens=_whole(usage, "input_tokens"),
        output_tokens=_whole(usage, "output_tokens"),
        cache_read_input_tokens=_whole(usage, "cache_read_input_tokens"),
        cache_creation_input_tokens=_whole(usage, "cache_creation_input_tokens"),
        cost_usd=as_number(envelope.get("total_cost_usd")),
    )
