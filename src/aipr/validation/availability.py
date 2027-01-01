"""Which keys and loop exits every path of a run carries to each point of it; pure, no I/O.

A Loop Until may end at its head, before any pass, when its answer is already there. Only the
paths that bring the answer leave that way, so besides the table of every path there is one per
answer, holding what the paths that bring it carry.
"""

from collections.abc import Iterator
from dataclasses import dataclass

from aipr.model import CONTINUE_TARGET, Loop, Procedure, Step
from aipr.validation.declarations import outer_items
from aipr.validation.loop_keys import exit_marks

_EVERY_PATH = ""
"""The name of the table of every path; every other table is named by an Until's answer."""

type _Cells = dict[str, set[str]]


def enter(procedure: Procedure, name: str) -> str:
    """The step the flow reaches when it goes to `name`: a Loop is entered at its first step."""
    loop = procedure.find_loop(name)
    return loop.steps[0] if loop else name


def enclosing_loops(procedure: Procedure, name: str) -> list[Loop]:
    """The loops around the loop `name`, itself included, innermost first."""
    chain: list[Loop] = []
    loop = procedure.find_loop(name)
    while loop is not None:
        chain.append(loop)
        loop = procedure.parent_loop(loop)
    return chain


def produced_names(step: Step) -> set[str]:
    """The keys a step writes, plus `<key>.<aggregation>` for each aggregation it computes."""
    names = {field.name for field in step.produces}
    names |= {f"{field.name}.{agg.name}" for field in step.produces for agg in step.aggregations}
    return names | {f"{field.name}.{ask.name}" for field in step.produces for ask in step.questions}


def into_keys(procedure: Procedure) -> set[str]:
    """The names of the Into lists of the loops."""
    return {loop.into for loop in procedure.loops if loop.into}


@dataclass(frozen=True)
class _Flow:
    """One way from a step, or from the head of a Loop Until, to a step."""

    source: str
    target: str
    left: tuple[Loop, ...]
    """The loops it leaves, innermost first; entering one of them again does not undo that."""
    from_head: bool = False


type _Landing = tuple[str, tuple[Loop, ...]]
"""Where a flow lands and the loops it has left on the way."""


def _leave(procedure: Procedure, loop: Loop, left: tuple[Loop, ...]) -> Iterator[_Landing]:
    """Where the exit of `loop` leads."""
    left = (*left, loop)
    parent = procedure.parent_loop(loop)
    if loop.exit != CONTINUE_TARGET:
        yield enter(procedure, loop.exit), left
    elif parent:
        yield from _end_pass(procedure, parent, left)


def _end_pass(procedure: Procedure, loop: Loop, left: tuple[Loop, ...]) -> Iterator[_Landing]:
    """Where the end of a pass of `loop` leads; the next pass of a For gets nothing of this one."""
    if loop.form != "for":
        yield loop.steps[0], left
    yield from _leave(procedure, loop, left)


def _step_landings(procedure: Procedure, step: Step) -> Iterator[_Landing]:
    for name in step.targets:
        if name != CONTINUE_TARGET:
            yield enter(procedure, name), ()
    loop = procedure.find_loop(step.loop)
    if loop and step.ends_pass:
        yield from _end_pass(procedure, loop, ())
    yield from _until_landings(procedure, step)


def _until_landings(procedure: Procedure, step: Step) -> Iterator[_Landing]:
    """Where `step` leads by writing the answer of an Until around it."""
    written = {field.name for field in step.produces}
    around = enclosing_loops(procedure, step.loop)
    for depth, loop in enumerate(around):
        if loop.form == "until" and loop.until_key in written:
            yield from _leave(procedure, loop, tuple(around[:depth]))


def _flows(procedure: Procedure, untils: list[Loop]) -> Iterator[_Flow]:
    for step in procedure.steps:
        for target, left in _step_landings(procedure, step):
            yield _Flow(step.name, target, left)
    for loop in untils:
        for target, left in _leave(procedure, loop, ()):
            yield _Flow(loop.name, target, left, from_head=True)


def _from_outside(procedure: Procedure, flow: _Flow, loop: Loop) -> bool:
    """Whether a flow to the first step of `loop` arrives at its head."""
    if loop in flow.left:
        return True
    if not flow.from_head:
        return flow.source not in loop.steps
    source = procedure.find_loop(flow.source)
    return source is None or not procedure.holds(loop, source)


def _answer_table(procedure: Procedure, loop: Loop) -> str:
    """The table of the paths that bring the answer of an Until; an item is on every path."""
    return _EVERY_PATH if loop.until_key in outer_items(procedure, loop) else loop.until_key


def _incoming(procedure: Procedure, flows: list[_Flow]) -> dict[str, list[_Flow]]:
    """The flows into each step; nothing flows into Start."""
    by_target: dict[str, list[_Flow]] = {step.name: [] for step in procedure.steps[1:]}
    for flow in flows:
        if flow.target in by_target:
            by_target[flow.target].append(flow)
    return by_target


def _arriving(
    procedure: Procedure, untils: list[Loop], flows: list[_Flow]
) -> dict[str, list[_Flow]]:
    """The flows into the head of each Loop Until."""
    return {
        loop.name: [
            flow
            for flow in flows
            if flow.target == loop.steps[0] and _from_outside(procedure, flow, loop)
        ]
        for loop in untils
    }


class _Tables:
    """The fixpoint over the flows: a cell per step, and per head of a Loop Until, in each table.

    Every cell starts full, which also stands for "no path gets here", and only narrows.
    """

    def __init__(self, procedure: Procedure) -> None:
        self._procedure = procedure
        self._untils = [each for each in procedure.loops if each.form == "until" and each.steps]
        self._made = {step.name: produced_names(step) for step in procedure.steps}
        self._writes = {
            step.name: {field.name for field in step.produces} for step in procedure.steps
        }
        self._answers = {loop.name: _answer_table(procedure, loop) for loop in self._untils}
        flows = list(_flows(procedure, self._untils))
        self._incoming = _incoming(procedure, flows)
        self._arriving = _arriving(procedure, self._untils, flows)
        self._steps: dict[str, _Cells] = {}
        self._heads: dict[str, _Cells] = {}
        self._fill()

    def _fill(self) -> None:
        every = set().union(*self._made.values())
        every |= into_keys(self._procedure)
        every |= exit_marks(self._procedure.loops, "")
        for table in {_EVERY_PATH, *self._answers.values()}:
            self._steps[table] = {step.name: set(every) for step in self._procedure.steps}
            self._heads[table] = {loop.name: set(every) for loop in self._untils}
        self._steps[_EVERY_PATH][self._procedure.steps[0].name] = set()

    def solve(self) -> None:
        changed = True
        while changed:
            changed = False
            for table in self._steps:
                changed |= self._narrow(table, self._steps[table], self._incoming)
                changed |= self._narrow(table, self._heads[table], self._arriving)

    def _narrow(self, table: str, cells: _Cells, arriving: dict[str, list[_Flow]]) -> bool:
        """Set each cell to what every flow into it carries; whether any cell changed."""
        changed = False
        for name, flows in arriving.items():
            if not flows:
                continue
            value = set.intersection(*(self._carried(table, flow) for flow in flows))
            if value != cells[name]:
                cells[name] = value
                changed = True
        return changed

    def _carried(self, table: str, flow: _Flow) -> set[str]:
        """The keys and exit marks a flow takes along; a For pass leaves only the Into list."""
        fors = [loop for loop in flow.left if loop.form == "for"]
        if fors:
            outer = fors[-1]
            marks = exit_marks(flow.left[flow.left.index(outer) :], flow.target)
            into = {outer.into} if outer.into else set[str]()
            return self._steps[table][outer.steps[0]] | into | marks
        held = self._head_exit if flow.from_head else self._after_step
        return held(table, flow.source) | exit_marks(flow.left, flow.target)

    def _after_step(self, table: str, name: str) -> set[str]:
        # A step that writes the answer starts the paths that bring it, whatever came before.
        if table in self._writes[name]:
            table = _EVERY_PATH
        return self._steps[table][name] | self._made[name]

    def _head_exit(self, table: str, loop: str) -> set[str]:
        """What a run that ends `loop` at its head has: what it had, which includes the answer."""
        return self._heads[table][loop] | self._heads[self._answers[loop]][loop]

    def every_path(self) -> dict[str, set[str]]:
        heads = {loop.name: self._head_exit(_EVERY_PATH, loop.name) for loop in self._untils}
        return self._steps[_EVERY_PATH] | heads


def guaranteed_keys(procedure: Procedure) -> dict[str, set[str]]:
    """Keys written, and loops exited, on every path to each step.

    Under the name of each Loop Until, also the keys held when it ends at its head.
    """
    if not procedure.steps:
        return {}
    tables = _Tables(procedure)
    tables.solve()
    return tables.every_path()
