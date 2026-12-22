"""Converting an aipr run into the record the AIP reference runtime writes (pure, no I/O)."""

import hashlib
from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import PurePosixPath

from aipr.errors import UsageError
from aipr.model import ANSWER_TYPES, KINDS, JsonObject, JsonValue, Procedure
from aipr.resources import RESOURCE_DIRECTORIES
from aipr.runs.run_entries import pass_marks

_KEYWORDS: Mapping[str, str] = {name: kind.keyword for name, kind in KINDS.items()}
_GROUPING = frozenset(name for name, kind in KINDS.items() if kind.group_type)
"""The kinds whose result holds the fields of a key, not keys of the state."""
_IDENTITY: JsonObject = {"agent": "aipr", "session": None, "user": None}


@dataclass(frozen=True)
class RecordMeta:
    """What the record needs besides the run itself."""

    bundle_id: str
    target: str
    workdir: str
    created: datetime
    finished: datetime


def is_bundled(path: PurePosixPath) -> bool:
    """Whether a file of the procedure folder (relative path) enters the bundle id."""
    return (
        len(path.parts) > 1
        and path.parts[0] in RESOURCE_DIRECTORIES
        and "__pycache__" not in path.parts[:-1]
        and path.name != ".DS_Store"
    )


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def bundle_id(source: bytes, files: Mapping[str, bytes]) -> str:
    """The sha256 of the manifest: the source hash, then each bundled file by sorted path."""
    lines = ["aip bundle 1", f"source {sha256_hex(source)}"]
    lines += [f"file {path} {sha256_hex(files[path])}" for path in sorted(files)]
    return sha256_hex(("".join(f"{line}\n" for line in lines)).encode("utf-8"))


def format_instant(instant: datetime) -> str:
    """UTC with milliseconds (truncated) and +00:00, as the reference writes it."""
    if instant.utcoffset() is None:
        raise UsageError(f"the time {instant.isoformat()} has no zone")
    return instant.astimezone(UTC).isoformat(timespec="milliseconds")


def _pass_marks(entry: JsonObject) -> tuple[JsonValue, list[JsonValue]]:
    number = entry.get("pass")
    if not isinstance(number, int):
        return None, []
    marks: list[JsonValue] = [
        {"loop": loop, "pass": each_pass - 1}
        for loop, each_pass in pass_marks(entry)
        if isinstance(each_pass, int)
    ]
    return number - 1, marks


def _answer_object(value: JsonValue) -> JsonValue:
    """A plain value as an answer object; an object that already has a value stays as it is."""
    if isinstance(value, dict) and "value" in value:
        return value
    return {"value": value}


def _producers(procedure: Procedure) -> dict[str, tuple[str, str]]:
    """For each produced key, the kind of its producing step and the type it declares."""
    found: dict[str, tuple[str, str]] = {}
    for step in procedure.steps:
        if step.kind == "start":
            continue
        for item in step.produces:
            found[item.name] = (step.kind, item.type)
    return found


def _wrap_members(aggregate: JsonObject) -> JsonObject:
    """Each aggregation of an Aggregate's key as an answer object."""
    return {name: _answer_object(held) for name, held in aggregate.items()}


def _wrap_key(producers: Mapping[str, tuple[str, str]], key: str, value: JsonValue) -> JsonValue:
    """The value of a whole key as the record writes it."""
    kind, declared = producers.get(key, ("", ""))
    if kind == "aggregate" and isinstance(value, dict):
        return _wrap_members(value)
    if declared in ANSWER_TYPES:
        return _answer_object(value)
    return value


def _wrap_field(producers: Mapping[str, tuple[str, str]], head: str, value: JsonValue) -> JsonValue:
    """The value of `<key>.<field>`: an aggregation is an answer; a Decide's answers already are."""
    return _answer_object(value) if producers.get(head, ("", ""))[0] == "aggregate" else value


def _wrap_object(producers: Mapping[str, tuple[str, str]], values: JsonValue) -> JsonValue:
    if not isinstance(values, dict):
        return values
    return {key: _wrap_key(producers, key, value) for key, value in values.items()}


def _wrap_input(
    producers: Mapping[str, tuple[str, str]], reads: tuple[str, ...], values: JsonValue
) -> JsonValue:
    if not isinstance(values, dict):
        return values
    wrapped = dict(values)
    for read in reads:
        head, dot, tail = read.partition(".")
        name = tail if dot else head
        if name in values:
            wrapped[name] = (
                _wrap_field(producers, head, values[name])
                if dot
                else _wrap_key(producers, head, values[name])
            )
    return wrapped


def _wrap_result(
    producers: Mapping[str, tuple[str, str]],
    kind: str,
    reads: tuple[str, ...],
    written: JsonValue,
) -> JsonValue:
    if kind == "aggregate" and isinstance(written, dict):
        return _wrap_members(written)
    if kind in _GROUPING:
        return written
    if kind == "end":
        return _wrap_input(producers, reads, written)
    # Start and Route write nothing, so only typed keys are left.
    return _wrap_object(producers, written)


@dataclass(frozen=True)
class HistoryReader:
    """Reads trace entries as record history; the procedure's tables are built once."""

    producers: Mapping[str, tuple[str, str]]
    reads: Mapping[str, tuple[str, ...]]
    """The keys each step reads; none for Start."""

    @classmethod
    def of(cls, procedure: Procedure) -> "HistoryReader":
        reads = {step.name: () if step.kind == "start" else step.reads for step in procedure.steps}
        return cls(_producers(procedure), reads)

    def finished(self, trace: Sequence[JsonValue]) -> Iterator[tuple[JsonObject, JsonObject]]:
        """Each trace entry of a finished step, with its record keys, in trace order."""
        for entry in trace:
            if isinstance(entry, dict) and (keys := self.keys(entry)) is not None:
                yield entry, keys

    def keys(self, entry: JsonObject) -> JsonObject | None:
        """The six keys a finished step has in the record; None for an entry that is not a step."""
        kind = _KEYWORDS.get(str(entry.get("kind")))
        if kind is None or entry.get("status") != "ok":
            return None
        current, passes = _pass_marks(entry)
        name = entry.get("step")
        reads = self.reads.get(name, ()) if isinstance(name, str) else ()
        return {
            "step": name,
            "kind": kind,
            "pass": current,
            "passes": passes,
            "input": _wrap_input(self.producers, reads, entry.get("input")),
            "result": _wrap_result(
                self.producers, str(entry.get("kind")), reads, entry.get("result")
            ),
        }


def _history(trace: list[JsonValue], reader: HistoryReader) -> list[JsonValue]:
    return [
        {
            **{key: keys[key] for key in ("step", "kind", "pass", "passes")},
            "at": entry.get("at"),
            "seconds": entry.get("seconds"),
            "input": keys["input"],
            "result": keys["result"],
            **_kind_fields(str(keys["kind"]), entry),
        }
        for entry, keys in reader.finished(trace)
    ]


_KIND_FIELDS: dict[str, tuple[tuple[str, JsonValue], ...]] = {
    "Task_Agent": (
        ("prompt", None),
        ("references", []),
        ("answered_by", {"agent": "", "session": None}),
        ("waited_seconds", 0.0),
    ),
    "Decide": (
        ("answered_by", None),
        ("model_seconds", 0.0),
        ("history_sent", False),
    ),
    "Aggregate": (("resolutions", None),),
    "Execute": (("script", None), ("stdin", None)),
    "Route": (("read", None), ("check", None), ("value", None), ("to", None)),
}


def _kind_fields(kind: str, entry: JsonObject) -> JsonObject:
    """The fields only the entries of this kind carry."""
    return {key: entry.get(key, default) for key, default in _KIND_FIELDS.get(kind, ())}


def _failure(record: JsonObject) -> JsonObject | None:
    failure = record.get("failure")
    if record.get("status") == "done":
        return None
    return failure if isinstance(failure, dict) else {"code": "server", "step": None}


def _error(failure: JsonObject) -> JsonObject:
    named = ("code", "step", "message")
    rest = {key: value for key, value in failure.items() if key not in named}
    return {
        "error": failure.get("code"),
        "step": failure.get("step"),
        "message": failure.get("message"),
        "pass": None,
        "passes": [],
        **rest,
    }


def _position(failure: JsonObject) -> str:
    step = failure.get("step")
    return f"step:{step}" if isinstance(step, str) else f"loop:{failure.get('loop')}"


def _requires_checked(trace: list[JsonValue], failure: JsonObject | None) -> bool:
    """Whether the Requires check passed: an Execute ran and the failure is not requires_unmet."""
    if failure is not None and failure.get("code") == "requires_unmet":
        return False
    return any(isinstance(entry, dict) and entry.get("kind") == "script" for entry in trace)


def build_record(run: JsonObject, procedure: Procedure, meta: RecordMeta) -> JsonObject:
    """The reference runtime's record of a finished or failed aipr run."""
    failure = _failure(run)
    raw_trace = run.get("trace")
    trace = raw_trace if isinstance(raw_trace, list) else []
    reader = HistoryReader.of(procedure)
    producers = reader.producers
    done_result = run.get("result")
    created = format_instant(meta.created)
    finished = format_instant(meta.finished)
    return {
        "run_id": run.get("run_id"),
        "bundle_id": meta.bundle_id,
        "name": procedure.name,
        "target": meta.target,
        "origin": "folder",
        "workdir": meta.workdir,
        "revision": None,
        "server": None,
        "recorded": False,
        "scripts": True,
        "created": created,
        "updated": finished,
        "run": {
            "started": created,
            "finished": finished,
            "identity": dict(_IDENTITY),
            "status": "failed" if failure else "done",
            "position": _position(failure) if failure else None,
            "state": _wrap_object(producers, run.get("state")),
            "loops": {},
            "history": _history(trace, reader),
            "pause": None,
            "error": _error(failure) if failure else None,
            "frames": [],
            "passes": [],
            "result": None if failure else _wrap_object(producers, done_result),
            "requires_checked": _requires_checked(trace, failure),
            "batch": 1,
        },
    }
