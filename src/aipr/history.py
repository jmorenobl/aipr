"""The run so far, as a Decide with `History true` sends it to the decision model (pure)."""

from collections.abc import Sequence

from aipr.model import JsonObject, JsonValue, LoopPass, Procedure
from aipr.record import HistoryReader


def _marks(entry: JsonObject) -> list[tuple[JsonValue, JsonValue]]:
    listed = entry.get("passes")
    if not isinstance(listed, list):
        return []
    return [(each.get("loop"), each.get("pass")) for each in listed if isinstance(each, dict)]


def _hidden(entry: JsonObject, passes: Sequence[LoopPass]) -> bool:
    """Whether the entry belongs to another pass of a For the step is in."""
    marks = _marks(entry)
    for depth, current in enumerate(passes):
        if current.word != "For":
            continue
        outside = [(each.loop, each.number) for each in passes[:depth]]
        if marks[:depth] != outside or len(marks) <= depth:
            continue
        if marks[depth] != (current.loop, current.number) and marks[depth][0] == current.loop:
            return True
    return False


def run_history(
    trace: Sequence[JsonValue], procedure: Procedure, passes: Sequence[LoopPass]
) -> tuple[JsonObject, ...]:
    """The finished steps the step running in `passes` may see, in trace order."""
    kept: list[JsonObject] = []
    reader = HistoryReader.of(procedure)
    for entry in trace:
        if not isinstance(entry, dict) or _hidden(entry, passes):
            continue
        keys = reader.keys(entry)
        if keys is not None:
            kept.append(keys)
    return tuple(kept)
