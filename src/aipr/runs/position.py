"""Where a run stopped, as its run file keeps it: pure, no I/O.

A run that failed at a step or was cancelled says which step to run next, the loops that had
exited and the loops that are open, outermost first, with what each needs to go on in its pass.
"""

from dataclasses import dataclass, field, replace

from aipr.jsonio import as_count
from aipr.model import JsonObject, JsonValue, Loop, Procedure, Step
from aipr.runs.objectlist import read_objects


@dataclass(frozen=True)
class FinishedPass:
    """A pass of a For that ended, and what it collected."""

    number: int
    value: JsonValue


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
    """What a For had collected from its finished passes, when none of its passes is open."""
    others: "tuple[OtherPass, ...]" = ()
    """The other passes of a For that has one waiting, by pass, instead of `collected`."""


@dataclass(frozen=True)
class WaitingPass:
    """A pass of a For that is left where it stopped while the others go on."""

    number: int
    state: JsonObject
    step: str
    exited: dict[str, int]
    loops: tuple[OpenLoop, ...]
    """The loops open inside the pass, around its step, outermost first."""
    next: str | None = None
    """As in a position: where the flow goes, if the step has ended."""


type OtherPass = FinishedPass | WaitingPass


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
    """Where a run goes on: at a step, in the loops open around it, after those that exited.

    With `next`, what is named has ended, and may be a loop: the flow goes on from there.
    """

    step: str
    exited: dict[str, int] = field(default_factory=dict)
    """The passes each loop ran, in the order the loops exited."""
    loops: tuple[OpenLoop, ...] = ()
    answers: tuple[GivenAnswer, ...] = ()
    """Answers accepted and not used yet, as when the run was cut after an answer."""
    next: str | None = None
    """Where the flow goes after the step or loop that ended; None if the step is to run."""


def _exited_json(exited: dict[str, int]) -> list[JsonValue]:
    """A list: a store may order the keys of an object again."""
    return [{"loop": name, "iterations": count} for name, count in exited.items()]


def _other_json(each: OtherPass) -> JsonObject:
    if isinstance(each, FinishedPass):
        return {"pass": each.number, "value": each.value}
    data: JsonObject = {
        "pass": each.number,
        "state": dict(each.state),
        "step": each.step,
        "exited": _exited_json(each.exited),
        "loops": [_loop_json(inner) for inner in each.loops],
    }
    if each.next is not None:
        data["next"] = each.next
    return data


def _loop_json(each: OpenLoop) -> JsonObject:
    data: JsonObject = {"loop": each.loop, "pass": each.number}
    if each.items:  # an open loop with a list is in the pass of one of its items
        data["items"] = list(each.items)
    if each.state is not None:
        data["state"] = dict(each.state)
        data["exited"] = _exited_json(each.exited)
        if each.others:
            data["passes"] = [_other_json(other) for other in each.others]
        else:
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
    if position.next is not None:
        data["next"] = position.next
    return data


def _read_exit(held: JsonObject) -> tuple[str, int] | None:
    name, count = held.get("loop"), as_count(held.get("iterations"))
    if not isinstance(name, str) or count is None:
        return None
    return name, count


def _read_exited(raw: JsonValue, procedure: Procedure) -> dict[str, int] | None:
    found = read_objects(raw, _read_exit)
    if found is None or any(procedure.find_loop(name) is None for name, _ in found):
        return None
    return dict(found)


def _read_element(raw: JsonObject, procedure: Procedure) -> Step | Loop | None:
    """The step a position names, or the loop if it has ended; None if it cannot be there."""
    name, after = raw.get("step"), raw.get("next")
    step = next((each for each in procedure.steps if each.name == name), None)
    if after is None:
        return step
    if step is not None:
        return step if after in step.targets or (after == "" and step.continues) else None
    loop = procedure.find_loop(name) if isinstance(name, str) else None
    return loop if loop is not None and after == loop.exit else None


def _read_next(raw: JsonObject) -> str | None:
    after = raw.get("next")
    return after if isinstance(after, str) else None


def _read_waiting(
    held: JsonObject, number: int, loop: Loop, procedure: Procedure
) -> WaitingPass | None:
    """A waiting pass: its step is inside the loop, and its loops are those between them."""
    state = held.get("state")
    exited = _read_exited(held.get("exited"), procedure)
    step = _read_element(held, procedure)
    if not isinstance(state, dict) or exited is None or step is None:
        return None
    around = _enclosing(procedure, step)
    names = [each.name for each in around]
    if loop.name not in names:
        return None
    inside = around[names.index(loop.name) + 1 :]
    loops = _read_open_loops(held.get("loops"), inside, procedure)
    if loops is None:
        return None
    return WaitingPass(number, state, step.name, exited, loops, _read_next(held))


def _read_other(held: JsonObject, loop: Loop, total: int, procedure: Procedure) -> OtherPass | None:
    """A pass of a For that is not the one the run is in: finished, or waiting."""
    number = as_count(held.get("pass"))
    if not number or number > total:  # passes count from 1
        return None
    if "step" in held:
        return _read_waiting(held, number, loop, procedure)
    return FinishedPass(number, held["value"]) if "value" in held else None


def _read_others(
    raw: JsonObject, over: OpenLoop, loop: Loop, procedure: Procedure
) -> tuple[OtherPass, ...] | None:
    """The other passes of a For: each once, with the pass the run is in there are no gaps."""

    def read(held: JsonObject) -> FinishedPass | WaitingPass | None:
        return _read_other(held, loop, len(over.items), procedure)

    found: tuple[FinishedPass | WaitingPass, ...] | None = read_objects(raw.get("passes"), read)
    if not found:
        return None
    numbers = sorted([*(each.number for each in found), over.number])
    if numbers != list(range(1, numbers[-1] + 1)):
        return None
    return tuple(sorted(found, key=lambda each: each.number))


def _read_for(raw: JsonObject, over: OpenLoop, loop: Loop, procedure: Procedure) -> OpenLoop | None:
    """A For is an Over that also keeps its state, its exits and what it collected."""
    state = raw.get("state")
    exited = _read_exited(raw.get("exited"), procedure)
    if not isinstance(state, dict) or exited is None:
        return None
    if "passes" in raw:
        others = _read_others(raw, over, loop, procedure)
        if others is None:
            return None
        return replace(over, state=state, exited=exited, others=others)
    collected = raw.get("collected")
    if not isinstance(collected, list) or len(collected) != over.number - 1:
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
    return over if loop.form == "over" else _read_for(raw, over, loop, procedure)


def _read_open_loop(raw: JsonValue, loop: Loop, procedure: Procedure) -> OpenLoop | None:
    if not isinstance(raw, dict) or raw.get("loop") != loop.name:
        return None
    number = as_count(raw.get("pass"))
    if not number:  # passes count from 1
        return None
    if loop.form in ("times", "until"):
        return OpenLoop(loop.name, number) if number <= loop.at_most else None
    return _read_listing_loop(raw, loop, number, procedure)


def _enclosing(procedure: Procedure, element: Step | Loop) -> list[Loop]:
    """The loops around a step or a loop, outermost first."""
    around: list[Loop] = []
    if isinstance(element, Loop):
        loop = procedure.parent_loop(element)
    else:
        loop = procedure.find_loop(element.loop) if element.loop else None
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


def _read_mark(held: JsonObject) -> tuple[str, int] | None:
    name, number = held.get("loop"), as_count(held.get("pass"))
    if not isinstance(name, str) or not number:
        return None
    return name, number


def _read_answer(held: JsonObject) -> GivenAnswer | None:
    marks = read_objects(held.get("passes"), _read_mark)
    step, updates = held.get("step"), held.get("updates")
    if isinstance(step, str) and isinstance(updates, dict) and marks is not None:
        return GivenAnswer(step, marks, updates)
    return None


def _read_answers(raw: JsonValue) -> tuple[GivenAnswer, ...] | None:
    """The answers a run file holds, none when it has no key for them; None if damaged."""
    return () if raw is None else read_objects(raw, _read_answer)


def read_position(raw: JsonValue, procedure: Procedure) -> Position | None:
    """The position a run file holds, or None if it has none or it is not one of the procedure.

    Its values are those of `raw`, not copies: whoever goes on from it copies them first.
    """
    if not isinstance(raw, dict):
        return None
    step = _read_element(raw, procedure)
    exited = _read_exited(raw.get("exited"), procedure)
    if step is None or exited is None:
        return None
    loops = _read_open_loops(raw.get("loops"), _enclosing(procedure, step), procedure)
    answers = _read_answers(raw.get("answers"))
    if loops is None or answers is None:
        return None
    return Position(step.name, exited, loops, answers, _read_next(raw))
