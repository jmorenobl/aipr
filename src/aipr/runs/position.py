"""Where a run stopped, as its run file keeps it: pure, no I/O.

A run that failed at a step or was cancelled says which step to run next, the loops that had
exited and the loops that are open, outermost first, with what each needs to go on in its pass.
"""

from dataclasses import dataclass, field, replace

from aipr.jsonio import as_count
from aipr.model import JsonObject, JsonValue, Loop, Procedure, Step


@dataclass(frozen=True)
class OpenLoop:
    """A loop the run was inside of, and the pass it was in (from 1)."""

    loop: str
    number: int
    items: tuple[JsonValue, ...] = ()
    """The list an Over or a For read when it began: the body may write the key again."""
    state: JsonObject | None = None
    """The state a For had when it began: each of its passes starts from it. Only a For has one."""
    exited: dict[str, int] = field(default_factory=dict)
    """The loops that had exited when a For began, as in `Position`."""
    collected: tuple[JsonValue, ...] = ()
    """What a For had collected from its finished passes."""


@dataclass(frozen=True)
class GivenAnswer:
    """An accepted answer to a pause that its step has not used yet."""

    step: str
    passes: tuple[tuple[str, int], ...]
    """Each loop around the step and its pass from 1, outermost first."""
    updates: JsonObject
    """What the answer adds to the state."""


@dataclass(frozen=True)
class Position:
    """The step to run next, the loops that exited before it and the loops open around it."""

    step: str
    exited: dict[str, int] = field(default_factory=dict)
    """The passes each loop ran, in the order the loops exited."""
    loops: tuple[OpenLoop, ...] = ()
    answers: tuple[GivenAnswer, ...] = ()
    """Answers accepted and not used yet, as when the run was cut after an answer."""


def _exited_json(exited: dict[str, int]) -> list[JsonValue]:
    """A list: a store may order the keys of an object again."""
    return [{"loop": name, "iterations": count} for name, count in exited.items()]


def _loop_json(each: OpenLoop) -> JsonObject:
    data: JsonObject = {"loop": each.loop, "pass": each.number}
    if each.items:  # an open loop with a list is in the pass of one of its items
        data["items"] = list(each.items)
    if each.state is not None:
        data["state"] = dict(each.state)
        data["exited"] = _exited_json(each.exited)
        data["collected"] = list(each.collected)
    return data


def _answer_json(given: GivenAnswer) -> JsonObject:
    marks: list[JsonValue] = [{"loop": name, "pass": number} for name, number in given.passes]
    return {"step": given.step, "passes": marks, "updates": dict(given.updates)}


def position_json(position: Position) -> JsonObject:
    """The position as the run file keeps it."""
    loops: list[JsonValue] = [_loop_json(each) for each in position.loops]
    data: JsonObject = {
        "step": position.step,
        "exited": _exited_json(position.exited),
        "loops": loops,
    }
    if position.answers:
        data["answers"] = [_answer_json(each) for each in position.answers]
    return data


def _read_exited(raw: JsonValue, procedure: Procedure) -> dict[str, int] | None:
    if not isinstance(raw, list):
        return None
    found: dict[str, int] = {}
    for each in raw:
        if not isinstance(each, dict):
            return None
        name, count = each.get("loop"), as_count(each.get("iterations"))
        if not isinstance(name, str) or procedure.find_loop(name) is None or count is None:
            return None
        found[name] = count
    return found


def _read_for(raw: JsonObject, over: OpenLoop, procedure: Procedure) -> OpenLoop | None:
    """A For is an Over that also keeps its state, its exits and what it collected."""
    state, collected = raw.get("state"), raw.get("collected")
    exited = _read_exited(raw.get("exited"), procedure)
    if not isinstance(state, dict) or exited is None or not isinstance(collected, list):
        return None
    if len(collected) != over.number - 1:
        return None
    return replace(over, state=state, exited=exited, collected=tuple(collected))


def _read_listing_loop(
    raw: JsonObject, loop: Loop, number: int, procedure: Procedure
) -> OpenLoop | None:
    """An Over or a For: its pass is one of the items it read when it began."""
    items = raw.get("items")
    if not isinstance(items, list) or number > len(items) or len(items) > loop.at_most:
        return None
    over = OpenLoop(loop.name, number, items=tuple(items))
    return over if loop.form == "over" else _read_for(raw, over, procedure)


def _read_open_loop(raw: JsonValue, loop: Loop, procedure: Procedure) -> OpenLoop | None:
    if not isinstance(raw, dict) or raw.get("loop") != loop.name:
        return None
    number = as_count(raw.get("pass"))
    if not number:  # passes count from 1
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


def _read_marks(raw: JsonValue) -> tuple[tuple[str, int], ...] | None:
    if not isinstance(raw, list):
        return None
    marks: list[tuple[str, int]] = []
    for each in raw:
        name = each.get("loop") if isinstance(each, dict) else None
        number = as_count(each.get("pass")) if isinstance(each, dict) else None
        if not isinstance(name, str) or not number:
            return None
        marks.append((name, number))
    return tuple(marks)


def _read_answers(raw: JsonValue) -> tuple[GivenAnswer, ...] | None:
    """The answers a run file holds, none when it has no key for them; None if damaged."""
    if raw is None:
        return ()
    if not isinstance(raw, list):
        return None
    found: list[GivenAnswer] = []
    for each in raw:
        held = each if isinstance(each, dict) else {}
        step, updates = held.get("step"), held.get("updates")
        marks = _read_marks(held.get("passes"))
        if not isinstance(step, str) or marks is None or not isinstance(updates, dict):
            return None
        found.append(GivenAnswer(step, marks, updates))
    return tuple(found)


def read_position(raw: JsonValue, procedure: Procedure) -> Position | None:
    """The position a run file holds, or None if it has none or it is not one of the procedure.

    Its values are those of `raw`, not copies: whoever goes on from it copies them first.
    """
    if not isinstance(raw, dict):
        return None
    name = raw.get("step")
    step = next((each for each in procedure.steps if each.name == name), None)
    exited = _read_exited(raw.get("exited"), procedure)
    if step is None or exited is None:
        return None
    loops = _read_open_loops(raw.get("loops"), _enclosing(procedure, step), procedure)
    answers = _read_answers(raw.get("answers"))
    if loops is None or answers is None:
        return None
    return Position(step.name, exited, loops, answers)
