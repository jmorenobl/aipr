"""Where a run stopped, as its run file keeps it: pure, no I/O.

A run that failed at a step or was cancelled says which step to run next, the loops that had
exited and the loops that are open, outermost first, with what each needs to go on in its pass.
"""

from copy import deepcopy
from dataclasses import dataclass, replace
from typing import TypeGuard

from aipr.model import JsonObject, JsonValue, Loop, Procedure, Step


@dataclass(frozen=True)
class ExitedLoop:
    """A loop the flow left, with the passes it ran."""

    loop: str
    iterations: int


@dataclass(frozen=True)
class OpenLoop:
    """A loop the run was inside of, and the pass it was in (from 1)."""

    loop: str
    number: int
    items: tuple[JsonValue, ...] | None = None
    """The list an Over or a For read when it began: the body may write the key again."""
    state: JsonObject | None = None
    """The state a For had when it began: each of its passes starts from it."""
    exited: tuple[ExitedLoop, ...] | None = None
    """The loops that had exited when a For began."""
    collected: tuple[JsonValue, ...] | None = None
    """What a For had collected from its finished passes."""


@dataclass(frozen=True)
class Position:
    """The step to run next, the loops that exited before it and the loops open around it."""

    step: str
    exited: tuple[ExitedLoop, ...] = ()
    loops: tuple[OpenLoop, ...] = ()


def _exited_json(exited: tuple[ExitedLoop, ...]) -> list[JsonValue]:
    return [{"loop": each.loop, "iterations": each.iterations} for each in exited]


def _loop_json(each: OpenLoop) -> JsonObject:
    data: JsonObject = {"loop": each.loop, "pass": each.number}
    if each.items is not None:
        data["items"] = list(each.items)
    if each.state is not None:
        data["state"] = dict(each.state)
    if each.exited is not None:
        data["exited"] = _exited_json(each.exited)
    if each.collected is not None:
        data["collected"] = list(each.collected)
    return data


def position_json(position: Position) -> JsonObject:
    """The position as the run file keeps it."""
    loops: list[JsonValue] = [_loop_json(each) for each in position.loops]
    return {"step": position.step, "exited": _exited_json(position.exited), "loops": loops}


def _is_count(value: object) -> TypeGuard[int]:
    return isinstance(value, int) and not isinstance(value, bool) and value >= 0


def _read_exited(raw: JsonValue, procedure: Procedure) -> tuple[ExitedLoop, ...] | None:
    if not isinstance(raw, list):
        return None
    found: list[ExitedLoop] = []
    for each in raw:
        if not isinstance(each, dict):
            return None
        name, count = each.get("loop"), each.get("iterations")
        if not isinstance(name, str) or procedure.find_loop(name) is None:
            return None
        if not _is_count(count):
            return None
        found.append(ExitedLoop(name, count))
    return tuple(found)


def _read_for(raw: JsonObject, over: OpenLoop, procedure: Procedure) -> OpenLoop | None:
    """A For is an Over that also keeps its state, its exits and what it collected."""
    state, collected = raw.get("state"), raw.get("collected")
    exited = _read_exited(raw.get("exited"), procedure)
    if not isinstance(state, dict) or exited is None or not isinstance(collected, list):
        return None
    if len(collected) != over.number - 1:
        return None
    return replace(over, state=deepcopy(state), exited=exited, collected=tuple(deepcopy(collected)))


def _read_listing_loop(
    raw: JsonObject, loop: Loop, number: int, procedure: Procedure
) -> OpenLoop | None:
    """An Over or a For: its pass is one of the items it read when it began."""
    items = raw.get("items")
    if not isinstance(items, list) or number > len(items) or len(items) > loop.at_most:
        return None
    over = OpenLoop(loop.name, number, items=tuple(deepcopy(items)))
    return over if loop.form == "over" else _read_for(raw, over, procedure)


def _read_open_loop(raw: JsonValue, loop: Loop, procedure: Procedure) -> OpenLoop | None:
    if not isinstance(raw, dict) or raw.get("loop") != loop.name:
        return None
    number = raw.get("pass")
    if not _is_count(number) or number < 1:
        return None
    if loop.form in ("times", "until"):
        return OpenLoop(loop.name, number) if number <= loop.at_most else None
    return _read_listing_loop(raw, loop, number, procedure)


def _enclosing(procedure: Procedure, step: Step) -> list[Loop]:
    """The loops around a step, outermost first."""
    around: list[Loop] = []
    loop = procedure.find_loop(step.loop) if step.loop else None
    while loop is not None:
        around.append(loop)
        loop = procedure.parent_loop(loop)
    around.reverse()
    return around


def _read_open_loops(
    listed: JsonValue, around: list[Loop], procedure: Procedure
) -> tuple[OpenLoop, ...] | None:
    """One open loop for each loop around the step, in order; None if any is not as it should be."""
    if not isinstance(listed, list) or len(listed) != len(around):
        return None
    found: list[OpenLoop] = []
    for each, loop in zip(listed, around, strict=True):
        read = _read_open_loop(each, loop, procedure)
        if read is None:
            return None
        found.append(read)
    return tuple(found)


def read_position(raw: JsonValue, procedure: Procedure) -> Position | None:
    """The position a run file holds, or None if it has none or it is not one of the procedure.

    Everything it returns is a copy: the run file it was read from is not shared.
    """
    if not isinstance(raw, dict):
        return None
    name = raw.get("step")
    step = next((each for each in procedure.steps if each.name == name), None)
    exited = _read_exited(raw.get("exited"), procedure)
    if step is None or exited is None:
        return None
    loops = _read_open_loops(raw.get("loops"), _enclosing(procedure, step), procedure)
    if loops is None:
        return None
    return Position(step.name, exited, loops)
