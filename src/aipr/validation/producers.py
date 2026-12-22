"""Checks that every key has one producer on any path; pure, no I/O."""

from collections.abc import Callable, Iterator, Mapping
from functools import partial

from aipr.errors import diagnostic
from aipr.model import CONTINUE_TARGET, Loop, Procedure, Step
from aipr.validation.availability import enclosing_loops, enter
from aipr.validation.graph import loop_names_around, step_successors
from aipr.validation.keys import repeated_in_a_step


def _outlives(procedure: Procedure, writer: str, holder: str) -> bool:
    """Whether a write made in the body of `writer` is still there in the body of `holder`.

    A For around the write that is not also around `holder` has dropped it by then.
    """
    around_holder = enclosing_loops(procedure, holder)
    return all(
        loop in around_holder for loop in enclosing_loops(procedure, writer) if loop.form == "for"
    )


def _may_be_there_at(procedure: Procedure, writer: str, holder: str, loop: Loop) -> bool:
    """Whether what `writer` leaves in the body of `holder` may be there when `loop` starts.

    It lasts as long as a pass of the innermost For around `holder`, so `loop` must be inside
    that For and be reached before the pass ends.
    """
    owner = next((each for each in enclosing_loops(procedure, holder) if each.form == "for"), None)
    if owner and not procedure.holds(owner, loop):
        return False
    successors = partial(_run_successors, within=owner.name if owner else "")
    return writer in _steps_before(procedure, procedure.step(loop.steps[0]), successors)


def _body_writes_of_item(procedure: Procedure, loop: Loop) -> Iterator[tuple[int, str]]:
    """A step of the body that produces the item, or a For nested in it that collects into it."""
    for name in loop.steps:
        for field in procedure.step(name).produces:
            if field.name == loop.item:
                yield field.line, f"{loop.item} is produced in {name}"
    for inner in procedure.loops:
        if inner.into == loop.item and procedure.holds(loop, inner):
            yield inner.line, f"{loop.item} is the Into list of For {inner.name}"


def _earlier_writes_of_item(procedure: Procedure, loop: Loop) -> Iterator[tuple[int, str]]:
    """A step outside the body whose write of the item may be there when the loop starts."""
    for step in procedure.steps:
        if step.name in loop.steps or all(field.name != loop.item for field in step.produces):
            continue
        if _may_be_there_at(procedure, step.name, step.loop, loop):
            yield loop.line, f"{loop.item} is produced in {step.name}"


def _earlier_lists_named_as_item(procedure: Procedure, loop: Loop) -> Iterator[tuple[int, str]]:
    """Another For, apart from this loop, that may have left its Into list under the item."""
    for other in procedure.loops:
        nested = other == loop or procedure.holds(loop, other) or procedure.holds(other, loop)
        if nested or other.into != loop.item:
            continue
        if _may_be_there_at(procedure, other.steps[0], other.parent, loop):
            yield loop.line, f"{loop.item} is the Into list of For {other.name}"


def _outer_items_named_as_item(procedure: Procedure, loop: Loop) -> Iterator[tuple[int, str]]:
    for outer in enclosing_loops(procedure, loop.parent):
        if outer.item == loop.item:
            yield loop.line, f"{loop.item} is the item of {outer.word} {outer.name}"


_ITEM_CLASHES = (
    _body_writes_of_item,
    _earlier_writes_of_item,
    _earlier_lists_named_as_item,
    _outer_items_named_as_item,
)


def _validate_item_producers(procedure: Procedure) -> None:
    """The item of a loop needs a free name: not held at the loop, nor written by its body."""
    for loop in (loop for loop in procedure.loops if loop.item):
        clashes = (clash for find in _ITEM_CLASHES for clash in find(procedure, loop))
        line, cause = next(clashes, (0, ""))
        if cause:
            raise diagnostic(
                line, f"duplicate_producer: {cause} and is the item of {loop.word} {loop.name}"
            )


def _refuse_repeated_keys(procedure: Procedure) -> None:
    """Refuse a step that produces one name twice, at the second."""
    for step, field in repeated_in_a_step(procedure, lambda step: step.produces):
        raise diagnostic(
            field.name_line, f"duplicate_producer: {field.name} is produced twice in {step.name}"
        )


def validate_duplicate_producers(procedure: Procedure) -> None:
    """Refuse a key produced twice in one step, or again on the path of an earlier producer."""
    _refuse_repeated_keys(procedure)
    _validate_item_producers(procedure)
    _validate_into_producers(procedure)
    graphs = {
        False: _predecessors(procedure, step_successors),
        True: _predecessors(procedure, _pass_successors),
    }
    around = {step.name: loop_names_around(procedure, step) for step in procedure.steps}
    for step in procedure.steps:
        earlier = _earlier_steps_on_path(procedure, step, graphs[bool(step.loop)], around)
        for field in step.produces:
            for other in earlier:
                if any(f.name == field.name for f in other.produces):
                    raise diagnostic(
                        field.line,
                        f"duplicate_producer: {field.name} "
                        f"is produced in {step.name} and already in {other.name}",
                    )


def _earlier_steps_on_path(
    procedure: Procedure,
    step: Step,
    predecessors: Mapping[str, set[str]],
    around: Mapping[str, set[str]],
) -> list[Step]:
    """Steps that run before `step`: within its own pass if it is in a loop, else on any path.

    `predecessors` follows pass edges for a step in a loop, every edge otherwise; `around` maps
    each step to the loops that hold it. Only steps whose writes are still there at `step`.
    """
    before = _walk_back(predecessors, step.name)
    mine = around[step.name]
    return [
        other
        for other in procedure.steps
        if other.name in before
        and other.name != step.name
        and (not mine or mine <= around[other.name])
        and _outlives(procedure, other.loop, step.loop)
    ]


def _pass_successors(procedure: Procedure, step: Step) -> set[str]:
    """Where `step` leads without going back to a loop head."""
    targets = [name for name in step.targets if name]
    loop = procedure.find_loop(step.loop)
    if step.ends_pass and loop and loop.exit != CONTINUE_TARGET:
        targets.append(loop.exit)
    return {enter(procedure, name) for name in targets}


def _run_successors(procedure: Procedure, step: Step, within: str) -> set[str]:
    """Where `step` leads, counting what a later pass sees: a Loop goes back, a For does not.

    The end of a pass of the loop named `within`, if any, leads nowhere.
    """
    targets = [name for name in step.targets if name != CONTINUE_TARGET]
    if step.ends_pass:
        targets += _after_pass(procedure, procedure.find_loop(step.loop), within)
    return {enter(procedure, name) for name in targets}


def _after_pass(procedure: Procedure, loop: Loop | None, within: str) -> list[str]:
    """Where the end of a pass of `loop` may lead, without the next pass of a For."""
    if loop is None or loop.name == within:
        return []
    again = [] if loop.form == "for" else [loop.steps[0]]
    if loop.exit != CONTINUE_TARGET:
        return [*again, loop.exit]
    return again + _after_pass(procedure, procedure.parent_loop(loop), within)


def _steps_before(
    procedure: Procedure, target: Step, successors: Callable[[Procedure, Step], set[str]]
) -> set[str]:
    """Steps that can run before `target`, following the edges `successors` gives."""
    return _walk_back(_predecessors(procedure, successors), target.name)


def _predecessors(
    procedure: Procedure, successors: Callable[[Procedure, Step], set[str]]
) -> dict[str, set[str]]:
    """For each step, the steps that lead straight to it along the edges `successors` gives."""
    predecessors: dict[str, set[str]] = {step.name: set() for step in procedure.steps}
    for step in procedure.steps:
        for name in successors(procedure, step) & predecessors.keys():
            predecessors[name].add(step.name)
    return predecessors


def _walk_back(predecessors: Mapping[str, set[str]], target: str) -> set[str]:
    """Every step that can run before `target` in the `predecessors` graph."""
    seen: set[str] = set()
    pending = [target]
    while pending:
        for name in predecessors[pending.pop()] - seen:
            seen.add(name)
            pending.append(name)
    return seen


def _validate_into_producers(procedure: Procedure) -> None:
    """The Into list is produced at the For header: nothing else may produce it."""
    for loop in (loop for loop in procedure.loops if loop.form == "for" and loop.into):
        if loop.into == loop.item:
            raise diagnostic(
                loop.line,
                f"duplicate_producer: {loop.into} is the item and the Into list of For {loop.name}",
            )
        _refuse_into_producer(procedure, loop)


def _refuse_into_producer(procedure: Procedure, loop: Loop) -> None:
    """A step that produces the Into list: on the header if it runs before the loop."""
    first = procedure.steps.index(procedure.step(loop.steps[0]))
    for index, step in enumerate(procedure.steps):
        for field in step.produces:
            if field.name != loop.into:
                continue
            before = index < first and not step.loop
            line = loop.line if before else field.line
            raise diagnostic(
                line,
                f"duplicate_producer: {field.name} "
                f"is produced in {step.name} and is the Into list of For {loop.name}",
            )
