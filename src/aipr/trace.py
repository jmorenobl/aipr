"""Trace of a finished or failed run, read back from its run file."""

import json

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


def format_entry(entry: JsonObject, detailed: bool = False) -> str:
    """One trace line: '<step> <kind> <status> attempts=<n>', plus one line per attempt."""
    values: list[JsonValue] = [entry.get("step"), entry.get("kind"), entry.get("status")]
    head = " ".join(str(value) for value in values)
    if entry.get("kind") == "loop":
        return f"{head} iterations={entry.get('iterations')} reason={entry.get('reason')}"
    pass_mark = f" pass={entry['pass']}" if "pass" in entry else ""
    lines = [head + f" attempts={entry.get('attempts')}{pass_mark}"]
    log = entry.get("log")
    if detailed and isinstance(log, list):
        for number, attempt in enumerate(log, start=1):
            if isinstance(attempt, dict):
                lines.append(_format_attempt(number, attempt))
    return "\n".join(lines)


def _format_attempt(number: int, attempt: JsonObject) -> str:
    answer = json.dumps(attempt.get("answer"))
    rejection = attempt.get("rejection")
    verdict = f"rejected: {rejection}" if rejection else "accepted"
    return f"  attempt {number}: {answer} {verdict}"
