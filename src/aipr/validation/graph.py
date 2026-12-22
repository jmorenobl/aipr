"""Edges of the procedure graph that several checks walk; pure, no I/O."""

from aipr.model import Procedure, Step
from aipr.validation.availability import enclosing_loops, enter


def step_successors(procedure: Procedure, step: Step) -> set[str]:
    targets = list(step.targets)
    loop = procedure.find_loop(step.loop)
    if step.ends_pass and loop:
        targets += [loop.steps[0], *procedure.exit_targets(loop)]
    return {enter(procedure, name) for name in targets if name}


def loop_names_around(procedure: Procedure, step: Step) -> set[str]:
    """Names of every loop whose body holds `step`, nested ones included."""
    return {loop.name for loop in enclosing_loops(procedure, step.loop)}
