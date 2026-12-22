"""Reading what a `claude -p --output-format json` envelope reports about its call."""

from aipr.jsonio import as_cost, as_count, parse_object
from aipr.ports import Usage


def usage_of(text: str) -> Usage | None:
    """The usage an envelope reports, or None when the text is none or measures nothing."""
    envelope = parse_object(text)
    if envelope is None or envelope.get("type") != "result":
        return None
    usage = envelope.get("usage")
    if not isinstance(usage, dict):
        return None
    found = Usage(
        input_tokens=as_count(usage.get("input_tokens")),
        output_tokens=as_count(usage.get("output_tokens")),
        cache_read_input_tokens=as_count(usage.get("cache_read_input_tokens")),
        cache_creation_input_tokens=as_count(usage.get("cache_creation_input_tokens")),
        cost_usd=as_cost(envelope.get("total_cost_usd")),
    )
    return None if found == Usage() else found
