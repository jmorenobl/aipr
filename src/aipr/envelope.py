"""Reading what a `claude -p --output-format json` envelope reports about its call."""

from aipr.jsonio import as_cost, as_count, parse_object
from aipr.model import JsonObject
from aipr.ports import Usage


def read_envelope(text: str) -> JsonObject | None:
    """The envelope in `text`, or None when the text is not an envelope."""
    envelope = parse_object(text)
    return envelope if envelope is not None and envelope.get("type") == "result" else None


def usage_of(text: str) -> Usage | None:
    """The usage an envelope reports, or None when the text is none or measures nothing."""
    envelope = read_envelope(text)
    return None if envelope is None else envelope_usage(envelope)


def envelope_usage(envelope: JsonObject) -> Usage | None:
    """The usage of an envelope already read, or None when it measures nothing."""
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
