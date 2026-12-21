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


def version_fields(record: JsonObject) -> JsonObject:
    """The bundle_id and config_id the run file has, as it has them; none for an older run file."""
    return {key: record[key] for key in ("bundle_id", "config_id") if key in record}


def version_lines(record: JsonObject) -> list[str]:
    """'bundle <id>' when the run file names its bundle, then 'config <id>' when it has a config."""
    lines: list[str] = []
    bundle = record.get("bundle_id")
    if isinstance(bundle, str):
        lines.append(f"bundle {bundle}")
    config = record.get("config_id")
    if isinstance(config, str):
        lines.append(f"config {config}")
    return lines


def format_entry(entry: JsonObject, detailed: bool = False) -> str:
    """One trace line: '<step> <kind> <status> attempts=<n>', plus one line per attempt."""
    values: list[JsonValue] = [entry.get("step"), entry.get("kind"), entry.get("status")]
    head = " ".join(str(value) for value in values)
    pass_mark = _pass_mark(entry)
    if entry.get("kind") == "loop":
        return (
            f"{head} iterations={entry.get('iterations')} reason={entry.get('reason')}{pass_mark}"
        )
    lines = [head + f" attempts={entry.get('attempts')}{pass_mark}"]
    log = entry.get("log")
    if detailed and isinstance(log, list):
        for number, attempt in enumerate(log, start=1):
            if isinstance(attempt, dict):
                lines.append(_format_attempt(number, attempt))
    return "\n".join(lines)


def pass_marks(entry: JsonObject) -> list[tuple[JsonValue, JsonValue]]:
    """(loop, pass) of every loop around a trace entry, outermost first; absent parts are None."""
    listed = entry.get("passes")
    if not isinstance(listed, list):
        return []
    return [(each.get("loop"), each.get("pass")) for each in listed if isinstance(each, dict)]


def _pass_mark(entry: JsonObject) -> str:
    """' pass=<p1>.<p2>…', the pass of every loop around the entry, outermost first."""
    if isinstance(entry.get("passes"), list):
        return " pass=" + ".".join(str(number) for _, number in pass_marks(entry))
    return f" pass={entry['pass']}" if "pass" in entry else ""


def _format_attempt(number: int, attempt: JsonObject) -> str:
    answer = json.dumps(attempt.get("answer"))
    rejection = attempt.get("rejection")
    verdict = f"rejected: {rejection}" if rejection else "accepted"
    return f"  attempt {number}: {answer} {verdict}"
