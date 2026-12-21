"""Readers of the shape of a run file's trace entries; pure, no I/O."""

from aipr.model import JsonObject, JsonValue


def pass_marks(entry: JsonObject) -> list[tuple[JsonValue, JsonValue]]:
    """(loop, pass) of every loop around a trace entry, outermost first; absent parts are None."""
    listed = entry.get("passes")
    if not isinstance(listed, list):
        return []
    return [(each.get("loop"), each.get("pass")) for each in listed if isinstance(each, dict)]
