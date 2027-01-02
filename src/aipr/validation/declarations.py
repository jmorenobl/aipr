"""What the names of a procedure stand for, from what it declares; pure, no I/O.

Each problem is a (line, "<code>: <message>") pair.
"""

from collections.abc import Iterator
from dataclasses import dataclass

from aipr.model import ANSWER_TYPES, Loop, Procedure, Step
from aipr.validation.loop_keys import RESERVED_KEYS, is_loop_path

_FOLDED = {"number": "float", "array": "list"}
"""The types that are another spelling of one."""
_VALUE_TYPES = {"true_or_false": "boolean", "choice": "string", "score": "string"}
"""The type of the plain value inside each answer."""
_TAKES_AN = frozenset({"integer", "object", "array", "aggregation"})


def with_article(kind: str) -> str:
    return f"{'an' if kind in _TAKES_AN else 'a'} {kind}"


def no_such_field(written: str, kind: str, field: str) -> str:
    """The complaint about `<written>.<field>` on a key declared as `kind`, which lacks it."""
    if kind in ANSWER_TYPES:
        return f"unknown_field: {written} is a {kind} answer; its fields are value and confidence"
    return f"unknown_field: {written} is {with_article(kind)} and has no field {field}"


def _folded(kind: str) -> str:
    return _FOLDED.get(kind, kind)


def outer_items(procedure: Procedure, loop: Loop) -> set[str]:
    """The items of the loops around `loop`: the pass that reaches it holds them."""
    items: set[str] = set()
    outer = procedure.parent_loop(loop)
    while outer is not None:
        items.add(outer.item)
        outer = procedure.parent_loop(outer)
    return items - {""}


def standing_for(procedure: Procedure, loop: Loop | None, path: str) -> str | None:
    """`path` with the item it starts with replaced by the key that item holds.

    The item is the one of `loop` or of a loop around it, and any other path is returned as it
    is. An item holds a known key only when For loops collect one key into its list: None for
    the item of any other list, as one that is itself the item of a loop around.
    """
    word, dot, rest = path.partition(".")
    while loop is not None and loop.item != word:
        loop = procedure.parent_loop(loop)
    if loop is None:
        return path
    if loop.items in outer_items(procedure, loop):
        return None
    collected = {each.collect for each in procedure.loops if each.into == loop.items}
    return f"{collected.pop()}{dot}{rest}" if len(collected) == 1 else None


@dataclass(frozen=True)
class _Declaration:
    """One place where a step says what a name is."""

    line: int
    name: str
    type: str
    """The word as written; `aggregation` for the key of an Aggregate, which writes none."""
    step: str
    labels: tuple[str, ...] = ()

    @property
    def agreed(self) -> tuple[str, tuple[str, ...]]:
        """What every declaration of one name has to share."""
        kind = _folded(self.type)
        # The order of a score's levels is their value; the labels of a choice are a set.
        return kind, tuple(sorted(self.labels)) if kind == "choice" else self.labels

    @property
    def described(self) -> str:
        labels = f" [{', '.join(self.labels)}]" if self.labels else ""
        return f"{with_article(self.type)}{labels}"


def _declarations_of(step: Step) -> Iterator[_Declaration]:
    """The keys a step declares, with the questions and aggregations of each."""
    for field in step.produces:
        kind = "aggregation" if step.kind == "aggregate" else field.type
        yield _Declaration(field.line, field.name, kind, step.name, field.labels)
        for ask in step.questions:
            name = f"{field.name}.{ask.name}"
            yield _Declaration(ask.line, name, ask.type, step.name, ask.labels)
        for each in step.aggregations:
            name = f"{field.name}.{each.name}"
            yield _Declaration(each.line, name, "true_or_false", step.name)


def _declarations(procedure: Procedure) -> list[_Declaration]:
    """Every declaration of the procedure, by line."""
    found = (each for step in procedure.steps for each in _declarations_of(step))
    return sorted(found, key=lambda each: each.line)


def _first_declarations(procedure: Procedure) -> dict[str, _Declaration]:
    first: dict[str, _Declaration] = {}
    for each in _declarations(procedure):
        first.setdefault(each.name, each)
    return first


def _disagreements(procedure: Procedure) -> Iterator[tuple[_Declaration, _Declaration]]:
    """Each declaration that differs from the first one of its name, with that first one."""
    first = _first_declarations(procedure)
    for each in _declarations(procedure):
        if each.agreed != first[each.name].agreed:
            yield each, first[each.name]


def declaration_problems(procedure: Procedure) -> Iterator[tuple[int, str]]:
    """Each declaration that gives its name another type than the first one does."""
    for later, first in _disagreements(procedure):
        yield (
            later.line,
            f"type_mismatch: {later.name} is produced as {later.described} in {later.step} "
            f"and as {first.described} in {first.step}",
        )


def disputed_names(procedure: Procedure) -> frozenset[str]:
    """The names whose declarations do not all agree."""
    return frozenset(later.name for later, _ in _disagreements(procedure))


def _declared_types(procedure: Procedure) -> dict[str, str]:
    """The folded type of each declared name, the one of its first declaration."""
    return {name: _folded(first.type) for name, first in _first_declarations(procedure).items()}


def _answer_field_type(kind: str, field: str) -> str | None:
    if kind not in ANSWER_TYPES:
        return None
    return {"value": _VALUE_TYPES[kind], "confidence": "float"}.get(field)


def type_of(procedure: Procedure, loop: Loop | None, path: str) -> str | None:
    """The folded type of what a step in `loop` reads as `path`; None when it is not known."""
    stood = standing_for(procedure, loop, path)
    if stood is None:
        return None
    if stood in {each.into for each in procedure.loops}:
        return "list"
    declared = _declared_types(procedure)
    if stood in declared:
        return declared[stood]
    base, _, field = stood.rpartition(".")
    if is_loop_path(procedure, stood):
        return "integer" if field in RESERVED_KEYS else None
    return _answer_field_type(declared.get(base, ""), field)


def typed_read_problems(procedure: Procedure) -> Iterator[tuple[int, str]]:
    """Each Read that writes a type its key does not have."""
    for step in procedure.steps:
        loop = procedure.find_loop(step.loop)
        for read in step.typed_reads:
            actual = type_of(procedure, loop, read.name)
            if actual is not None and actual != _folded(read.type):
                yield (
                    read.line,
                    f"type_mismatch: {read.name} is read as {with_article(read.type)} "
                    f"in {step.name}, but it is {with_article(actual)}",
                )
