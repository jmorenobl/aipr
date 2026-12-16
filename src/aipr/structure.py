"""The shape a parsed procedure must have; pure, no I/O."""

from collections.abc import Callable

from aipr.errors import ProcedureError
from aipr.model import KIND_NAMES, Procedure, Step

type StepCheck = Callable[[Step], None]


def _require_script(step: Step) -> None:
    if step.script:
        return
    raise ProcedureError(
        f"procedure.aip:{step.line}: error missing_clause: "
        f"{KIND_NAMES[step.kind]} {step.name} has no Run_Script"
    )


def _require_python_launch(step: Step) -> None:
    """The one launch aipr supports: python, the step's own script, then its arguments."""
    launch = step.command[:2]
    if not step.command or launch == ("python", step.script):
        return
    raise ProcedureError(
        f"procedure.aip:{step.command_line}: error unsupported: the Command of {step.name} "
        f"starts with '{' '.join(launch)}': aipr launches a script only as "
        f"'python {step.script}', followed by its arguments"
    )


def _require_way_on(step: Step) -> None:
    if step.next_step or step.continues:
        return
    subject, advice = f"{KIND_NAMES[step.kind]} {step.name}", ", or Continue in a loop body"
    if step.kind == "start":
        subject, advice = KIND_NAMES[step.kind], ""
    raise ProcedureError(
        f"procedure.aip:{step.line}: error missing_next_step: "
        f"{subject} does not say where it goes; add Next_Step <step>{advice}"
    )


def _require_one_read(step: Step) -> None:
    count = len(step.reads)
    if count == 1:
        return
    read = f"{count} keys" if count else "no key"
    raise ProcedureError(
        f"procedure.aip:{step.line}: error route_reads_one: "
        f"{KIND_NAMES[step.kind]} {step.name} reads {read}, and a Route reads one answer"
    )


def _require_distinct_branches(step: Step) -> None:
    seen: set[str] = set()
    for (label, _), line in zip(step.branches, step.branch_lines, strict=True):
        if label in seen:
            raise ProcedureError(
                f"procedure.aip:{line}: error duplicate_branch: "
                f"{label} already has a branch in {step.name}"
            )
        seen.add(label)


_STEP_CHECKS: dict[str, tuple[StepCheck, ...]] = {
    "start": (_require_way_on,),
    "agent": (_require_way_on,),
    "script": (_require_script, _require_python_launch, _require_way_on),
    "decide": (_require_way_on,),
    "aggregate": (_require_way_on,),
    "route": (_require_one_read, _require_distinct_branches),
}
"""The checks of each step kind, run in order; an End has none."""


def validate_structure(procedure: Procedure) -> None:
    """Refuse a procedure with no Start step or with a step of the wrong shape."""
    if all(step.kind != "start" for step in procedure.steps):
        raise ProcedureError("error missing_start: the procedure has no Start")
    for step in procedure.steps:
        for check in _STEP_CHECKS.get(step.kind, ()):
            check(step)
