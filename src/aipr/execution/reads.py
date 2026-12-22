"""What a step reads must be in the state, with the type its Read writes, before it runs."""

from aipr.errors import StepFailedError
from aipr.execution.gates import mistyped
from aipr.model import JsonObject, KindName, Step
from aipr.paths import resolve_path

_UNCHECKED_KINDS: tuple[KindName, ...] = ("start", "end")
"""Start reads nothing from before it, and End leaves out what the run did not produce."""


def refuse_reads(step: Step, visible: Step, state: JsonObject) -> None:
    """Raise for the first read not in the state, else for the first typed Read that misfits.

    `step` holds the paths as written; `visible` the names they reach the step under, in the
    same order, where a dotted path that was not found keeps its dots.
    """
    if step.kind in _UNCHECKED_KINDS:
        return
    for path, name in zip(step.reads, visible.reads, strict=True):
        if name not in state:
            raise _invalid_read(step, f"{path} is not in the state")
    for read in step.typed_reads:
        # By path, not by last word: two dotted reads can share their last word.
        rejection = mistyped(read, resolve_path(state, read.name)[1])
        if rejection:
            raise _invalid_read(step, rejection)


def _invalid_read(step: Step, reason: str) -> StepFailedError:
    return StepFailedError(step.name, reason, code="invalid_input")
