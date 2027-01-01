"""Trace of a finished or failed run, read back from its run file."""

import json

from aipr.errors import UsageError
from aipr.model import JsonObject, JsonValue
from aipr.runs.run_entries import pass_marks


def trace_entries(
    record: JsonObject, step: str | None, allow_empty: bool = False
) -> list[JsonObject]:
    """The trace entries of a run record, optionally only those of one step; a step that only
    waits in a pause has none, and `allow_empty` accepts that."""
    raw = record.get("trace")
    entries = [entry for entry in raw if isinstance(entry, dict)] if isinstance(raw, list) else []
    if step is None:
        return entries
    selected = [entry for entry in entries if entry.get("step") == step]
    if not selected and not allow_empty:
        raise UsageError(f"step {step} did not run")
    return selected


_ATTEMPT_KEYS = ("answer", "rejection")


def _trimmed_attempt(attempt: JsonValue) -> JsonValue:
    if not isinstance(attempt, dict):
        return attempt
    return {key: attempt[key] for key in _ATTEMPT_KEYS if key in attempt}


def trace_view(entry: JsonObject) -> JsonObject:
    """The entry as `trace --json` prints it: each attempt of its log keeps only its answer and
    its rejection; the run file keeps the rest (the usage of the calls, for one)."""
    log = entry.get("log")
    if not isinstance(log, list):
        return entry
    return {**entry, "log": [_trimmed_attempt(attempt) for attempt in log]}


def _pause_tasks(record: JsonObject, step: str | None) -> list[JsonObject]:
    """The tasks a paused run waits for, optionally only those at one step."""
    pause = record.get("pause")
    if not isinstance(pause, dict) or (step is not None and pause.get("step") != step):
        return []
    tasks = pause.get("tasks")
    return [task for task in tasks if isinstance(task, dict)] if isinstance(tasks, list) else []


def waits_at(record: JsonObject, step: str | None) -> bool:
    """Whether the run is paused at this step."""
    return bool(_pause_tasks(record, step))


def pause_lines(record: JsonObject, step: str | None) -> list[str]:
    """One line per task of the pause: '<step> agent paused attempts=0', with its pass from 1."""
    pause = record.get("pause")
    if not isinstance(pause, dict):
        return []
    lines: list[str] = []
    for task in _pause_tasks(record, step):
        entry: JsonObject = {
            "step": pause.get("step"),
            "kind": "agent",
            "status": "paused",
            "attempts": 0,
        }
        passes: list[JsonValue] = [
            {"loop": each.get("loop"), "pass": number + 1}
            for each in _task_passes(task)
            if isinstance(number := each.get("pass"), int)
        ]
        if passes:
            entry["passes"] = passes
        lines.append(format_entry(entry))
    return lines


def _task_passes(task: JsonObject) -> list[JsonObject]:
    listed = task.get("passes")
    return [each for each in listed if isinstance(each, dict)] if isinstance(listed, list) else []


_VERSION_KEYS: tuple[tuple[str, str], ...] = (("bundle_id", "bundle"), ("config_id", "config"))


def version_fields(record: JsonObject) -> JsonObject:
    """The bundle_id and config_id the run file has, as it has them; none for an older run file."""
    return {key: record[key] for key, _ in _VERSION_KEYS if key in record}


def version_lines(record: JsonObject) -> list[str]:
    """'bundle <id>' when the run file names its bundle, then 'config <id>' when it has a config."""
    return [
        f"{label} {value}"
        for key, label in _VERSION_KEYS
        if isinstance(value := record.get(key), str)
    ]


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
