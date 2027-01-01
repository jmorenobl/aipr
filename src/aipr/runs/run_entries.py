"""Readers of the shape of a run file's trace entries; pure, no I/O."""

from aipr.model import JsonObject, JsonValue

type Marks = list[tuple[JsonValue, JsonValue]]


def pass_marks(entry: JsonObject) -> Marks:
    """(loop, pass) of every loop around a trace entry, outermost first; absent parts are None."""
    listed = entry.get("passes")
    if not isinstance(listed, list):
        return []
    return [(each.get("loop"), each.get("pass")) for each in listed if isinstance(each, dict)]


def _is_later(held: JsonValue, marks: Marks) -> bool:
    """Whether an entry belongs to a later pass of the first loop where it and `marks` differ."""
    if not isinstance(held, dict):
        return False
    for (loop, number), (mine, wanted) in zip(pass_marks(held), marks, strict=False):
        if loop != mine:
            return False
        if number != wanted:
            return isinstance(number, int) and isinstance(wanted, int) and number > wanted
    return False


def add_entry(trace: list[JsonValue], entry: JsonObject) -> None:
    """Put an entry in a trace after the entries of its pass and before those of later passes.

    Passes of a For that waited for an answer end after the passes that did not wait.
    """
    marks = pass_marks(entry)
    at = len(trace)
    while at and _is_later(trace[at - 1], marks):
        at -= 1
    trace.insert(at, entry)
