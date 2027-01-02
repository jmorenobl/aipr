"""A pass that reached a step which pauses: what it keeps so the others can go on."""

from collections.abc import Mapping
from dataclasses import dataclass, replace

from aipr.model import JsonObject, JsonValue
from aipr.runs.position import FinishedPass, OpenLoop, OtherPass, Position, WaitingPass

type Task = tuple[str, JsonObject]
"""A task of a pause with the step it waits at."""


@dataclass(frozen=True)
class Waiting:
    """The flow stopped at a step that pauses, and every task that waits from there."""

    step: str
    state: JsonObject
    exited: dict[str, int]
    loops: tuple[OpenLoop, ...]
    """The loops open when it stopped, outermost first."""
    tasks: tuple[Task, ...]


def pause_tasks(waiting: Waiting) -> list[JsonValue]:
    """The tasks of the pause: those at the step the run stops at, counted from 0."""
    here = [task for step, task in waiting.tasks if step == waiting.step]
    return [{**task, "index": index} for index, task in enumerate(here)]


def as_waiting_pass(number: int, waiting: Waiting, depth: int) -> WaitingPass:
    """The pass of a For at `depth` that stopped as `waiting` says."""
    at = Position(waiting.step, waiting.exited, waiting.loops[depth + 1 :])
    return WaitingPass(number, waiting.state, at)


def open_pass(opened: OpenLoop, number: int, others: Mapping[int, OtherPass]) -> OpenLoop:
    """A For in its pass `number`: what its other passes hold, as its position keeps it.

    They are collected values as long as they are the passes before it, all finished.
    """
    ordered = [others[each] for each in sorted(others)]
    values = tuple(each.value for each in ordered if isinstance(each, FinishedPass))
    if len(values) == len(ordered) and sorted(others) == list(range(1, number)):
        return replace(opened, number=number, collected=values, others=())
    return replace(opened, number=number, collected=(), others=tuple(ordered))


def stop_for(
    opened: OpenLoop,
    prefix: tuple[OpenLoop, ...],
    others: Mapping[int, OtherPass],
    waited: Mapping[int, Waiting],
) -> Waiting:
    """Where a For stops when every pass has ended or waits: at the first pass that waits.

    `prefix` are the loops around the For; the waiting passes are in `waited` by pass.
    """
    first = min(waited)
    at = waited[first]
    rest = {number: each for number, each in others.items() if number != first}
    loops = (*prefix, open_pass(opened, first, rest), *at.loops[len(prefix) + 1 :])
    tasks = tuple(task for number in sorted(waited) for task in waited[number].tasks)
    return Waiting(at.step, at.state, at.exited, loops, tasks)
