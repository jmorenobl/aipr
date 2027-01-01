"""What a pause says: the step it waits at and, for each task, what is needed to answer it."""

from collections.abc import Sequence

from aipr.errors import UsageError
from aipr.execution.agent_step import render_instruction
from aipr.execution.executors import read_state
from aipr.model import JsonObject, JsonValue, Loop, LoopPass, Procedure, Step

PAUSE_KIND = "task"


def _loop_marks(passes: Sequence[LoopPass]) -> JsonObject:
    """The pass of the innermost loop and of every loop around, counted from 0."""
    if not passes:
        return {"pass": None, "passes": []}
    listed: list[JsonValue] = [{"loop": each.loop, "pass": each.number - 1} for each in passes]
    return {"pass": passes[-1].number - 1, "passes": listed}


def _cap_marks(procedure: Procedure, passes: Sequence[LoopPass]) -> JsonObject:
    """`pass_of` and `last_pass` when the innermost loop is an Until or a Times."""
    if not passes:
        return {}
    innermost = passes[-1]
    loop: Loop | None = procedure.find_loop(innermost.loop)
    if loop is None or loop.form not in ("until", "times"):
        return {}
    return {"pass_of": loop.at_most, "last_pass": innermost.number == loop.at_most}


def pause_task(
    procedure: Procedure,
    step: Step,
    visible: Step,
    state: JsonObject,
    passes: Sequence[LoopPass],
    index: int = 0,
) -> JsonObject:
    """One task of a pause: the step as it would be asked at this pass of its loops."""
    references: list[JsonValue] = [
        {"path": path, "description": text} for path, text in step.references
    ]
    labels: JsonObject = {item.name: list(item.labels) for item in step.produces if item.labels}
    return {
        "index": index,
        **_loop_marks(passes),
        **_cap_marks(procedure, passes),
        "prompt": render_instruction(step, state),
        "state": read_state(visible, state),
        "references": references,
        "answer_with": {item.name: item.type for item in step.produces},
        "labels": labels,
        "descriptions": {item.name: item.description for item in step.produces},
    }


def pause_is_over(run_id: str, pause_id: int) -> UsageError:
    """What is told to whoever comes late: another answer or a cancel got to the pause first."""
    return UsageError(f"pause {pause_id} of run {run_id} is over: it was answered or cancelled")


def pause_object(pause_id: int, step: str, since: str, tasks: list[JsonValue]) -> JsonObject:
    """The pause as the run file and the result keep it."""
    return {"id": pause_id, "kind": PAUSE_KIND, "step": step, "since": since, "tasks": tasks}
