"""Trace of a finished or failed run, read back from its run file."""

from aipr.errors import UsageError
from aipr.model import JsonObject, JsonValue


def trace_entries(record: JsonObject, step: str | None) -> list[JsonObject]:
    """The trace entries of a run record, optionally only those of one step."""
    raw = record.get("trace")
    entries = [entry for entry in raw if isinstance(entry, dict)] if isinstance(raw, list) else []
    if step is None:
        return entries
    selected = [entry for entry in entries if entry.get("step") == step]
    if not selected:
        raise UsageError(f"step {step} did not run")
    return selected


def format_entry(entry: JsonObject) -> str:
    """One trace line: '<step> <kind> <status> attempts=<n>'."""
    values: list[JsonValue] = [entry.get("step"), entry.get("kind"), entry.get("status")]
    return " ".join(str(value) for value in values) + f" attempts={entry.get('attempts')}"
