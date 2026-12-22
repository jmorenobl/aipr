"""Checks of the flow of a procedure: names, loops, cycles, reachability; pure, no I/O."""

from collections.abc import Iterator

from aipr.errors import diagnostic
from aipr.model import CONTINUE_TARGET, Procedure, Step
from aipr.validation.availability import enclosing_loops
from aipr.validation.graph import loop_names_around, step_successors


def validate_unique_names(procedure: Procedure) -> None:
    """Refuse two steps or loops that share a name; they share one namespace."""
    named = [(step.line, step.name) for step in procedure.steps]
    named += [(loop.line, loop.name) for loop in procedure.loops]
    seen: set[str] = set()
    for line, name in sorted(named, key=lambda item: item[0]):
        if name in seen:
            raise diagnostic(line, f"duplicate_step: {name} is defined more than once")
        seen.add(name)


def _loop_bodies(procedure: Procedure) -> dict[str, set[str]]:
    """For each loop, the names a flow inside it may go to: its steps and its nested loops."""
    bodies = {loop.name: set(loop.steps) for loop in procedure.loops}
    for inner in procedure.loops:
        parent = procedure.parent_loop(inner)
        if parent:
            bodies[parent.name].add(inner.name)
    return bodies


def _validate_loop_exits(procedure: Procedure, bodies: dict[str, set[str]]) -> None:
    """Refuse a nested loop whose exit line goes outside the loop that contains it."""
    for loop in procedure.loops:
        parent = procedure.parent_loop(loop)
        if parent and loop.exit != CONTINUE_TARGET and loop.exit not in bodies[parent.name]:
            raise diagnostic(
                loop.exit_line,
                f"flow_leaves_body: {loop.word} {loop.name} "
                f"exits to {loop.exit}, which is outside {parent.word} {parent.name}",
            )


def validate_loop_flow(procedure: Procedure) -> None:
    """Refuse a jump of a body step, or a nested loop's exit, that leaves the enclosing body."""
    bodies = _loop_bodies(procedure)
    _validate_loop_exits(procedure, bodies)
    for step in procedure.steps:
        loop = procedure.find_loop(step.loop)
        if loop is None:
            continue
        for target, line in step.jumps:
            if target != CONTINUE_TARGET and target not in bodies[loop.name]:
                raise diagnostic(
                    line,
                    f"flow_leaves_body: {step.name} "
                    f"goes to {target}, which is outside {loop.word} {loop.name}",
                )


def validate_loop_entry(procedure: Procedure) -> None:
    """Refuse a jump or a loop exit into a body from outside: a body is entered by its loop's name.

    The first such line of the file is reported.
    """
    loop_of = {step.name: step.loop for step in procedure.steps}
    problems: list[tuple[int, str]] = []
    for subject, around, target, line in _transfers(procedure):
        loop = procedure.find_loop(loop_of.get(target, ""))
        if loop and loop.name not in around:
            problems.append(
                (line, f"{subject} to {target}, which is inside {loop.word} {loop.name}")
            )
    if problems:
        line, problem = min(problems)
        raise diagnostic(line, f"jump_into_body: {problem}")


def _transfers(procedure: Procedure) -> Iterator[tuple[str, set[str], str, int]]:
    """Every jump and loop exit: (subject, loops around the source, target, line)."""
    for step in procedure.steps:
        around = loop_names_around(procedure, step)
        for target, line in step.jumps:
            yield f"{step.name} goes", around, target, line
    for loop in procedure.loops:
        around = {outer.name for outer in enclosing_loops(procedure, loop.name)} - {loop.name}
        yield f"{loop.word} {loop.name} exits", around, loop.exit, loop.exit_line


def validate_no_cycle_without_loop(procedure: Procedure) -> None:
    """Refuse a flow that, within one body, goes back to a node that already led to it."""
    scopes = [""] + [loop.name for loop in procedure.loops]
    for scope in scopes:
        edges: dict[str, list[tuple[str, int]]] = {}
        for loop in procedure.loops:
            parent = procedure.parent_loop(loop)
            if (parent.name if parent else "") == scope:
                edges[loop.name] = [(loop.exit, loop.exit_line)]
        for step in procedure.steps:
            if (step.loop or "") == scope:
                edges[step.name] = list(step.jumps)
        done: set[str] = set()
        for first in edges:
            _walk(edges, first, done)


def _walk(edges: dict[str, list[tuple[str, int]]], first: str, done: set[str]) -> None:
    """Depth-first walk that refuses the first edge leading back to a node on the path.

    Iterative, with an explicit stack, so a long chain of steps does not exhaust Python's
    recursion limit.
    """
    if first in done:
        return
    on_path = {first}
    stack = [(first, iter(edges[first]))]
    while stack:
        name, pending = stack[-1]
        for target, line in pending:
            if target not in edges or target in done:
                continue
            if target in on_path:
                raise diagnostic(
                    line, f"cycle_without_loop: {name} goes back to {target} and there is no Loop"
                )
            on_path.add(target)
            stack.append((target, iter(edges[target])))
            break
        else:
            stack.pop()
            on_path.discard(name)
            done.add(name)


def validate_reachable(procedure: Procedure) -> None:
    """Refuse the first step of the file that no path from the first step reaches."""
    if not procedure.steps:
        return
    seen = _reached_steps(procedure)
    for step in procedure.steps:
        if step.name not in seen:
            line, subject = _unreached_subject(procedure, step, seen)
            problem = f"{subject} is not reached by any step"
            raise diagnostic(line, f"unreachable_step: {problem}")


def _reached_steps(procedure: Procedure) -> set[str]:
    by_name = {step.name: step for step in procedure.steps}
    seen = {procedure.steps[0].name}
    pending = [procedure.steps[0]]
    while pending:
        for name in step_successors(procedure, pending.pop()):
            if name in by_name and name not in seen:
                seen.add(name)
                pending.append(by_name[name])
    return seen


def _unreached_subject(procedure: Procedure, step: Step, seen: set[str]) -> tuple[int, str]:
    """What to report for an unreached `step`: the outermost loop nothing enters, else the step."""
    unentered = [
        loop for loop in enclosing_loops(procedure, step.loop) if loop.steps[0] not in seen
    ]
    if unentered:
        return unentered[-1].line, f"{unentered[-1].word} {unentered[-1].name}"
    return step.line, step.name
