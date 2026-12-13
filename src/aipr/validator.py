"""Cross-checks between procedure.aip and aipr.toml; pure, no I/O."""

from aipr.errors import ProcedureError
from aipr.model import Config, Procedure, Step


def _successors(step: Step) -> set[str]:
    return {name for name in (step.next_step, *(target for _, target in step.branches)) if name}


def _keys_before(procedure: Procedure, target: Step) -> set[str]:
    """Keys produced by the steps that can run before `target`."""
    predecessors: dict[str, set[str]] = {step.name: set() for step in procedure.steps}
    for step in procedure.steps:
        for name in _successors(step) & predecessors.keys():
            predecessors[name].add(step.name)
    seen: set[str] = set()
    pending = [target.name]
    while pending:
        for name in predecessors[pending.pop()] - seen:
            seen.add(name)
            pending.append(name)
    return {field.name for step in procedure.steps if step.name in seen for field in step.produces}


def validate_reachable(procedure: Procedure) -> None:
    """Refuse a step that no path from the first step reaches."""
    if not procedure.steps:
        return
    by_name = {step.name: step for step in procedure.steps}
    seen = {procedure.steps[0].name}
    pending = [procedure.steps[0]]
    while pending:
        for name in _successors(pending.pop()):
            if name in by_name and name not in seen:
                seen.add(name)
                pending.append(by_name[name])
    for step in procedure.steps:
        if step.name not in seen:
            raise ProcedureError(
                f"procedure.aip: error unreachable_step: {step.name} is not reached by any step"
            )


def validate_reads(procedure: Procedure) -> None:
    """Refuse a step that reads a key no earlier step produces."""
    for step in procedure.steps:
        known = _keys_before(procedure, step)
        for key in step.reads:
            if key not in known:
                raise ProcedureError(
                    f"procedure.aip:{step.reads_line}: error unknown_key: {key} "
                    f"is read in {step.name} before any step produces it"
                )


def validate_config(procedure: Procedure, config: Config) -> None:
    """Refuse an aipr.toml that configures a step that is not a Task_Agent."""
    agents = {step.name for step in procedure.steps if step.kind == "agent"}
    for name, _ in config.steps:
        if name not in agents:
            raise ProcedureError(f"error unknown_step: aipr.toml: {name} is not a Task_Agent step")
