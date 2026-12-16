"""What the names of a procedure stand for, from what it declares; pure, no I/O.

Each problem is a (line, "<code>: <message>") pair.
"""

from collections.abc import Iterator

from aipr.loop_keys import RESERVED_KEYS, is_loop_path
from aipr.model import ANSWER_TYPES, Loop, Procedure

_FOLDED = {"number": "float", "array": "list", "aggregate": "aggregation"}
"""The types that are another spelling of one; an Aggregate's key is modelled as `aggregate`."""
_VALUE_TYPES = {"true_or_false": "boolean", "choice": "string", "score": "string"}
"""The type of the plain value inside each answer."""
_TAKES_AN = frozenset({"integer", "object", "array", "aggregation"})


def with_article(kind: str) -> str:
    return f"{'an' if kind in _TAKES_AN else 'a'} {kind}"


def _folded(kind: str) -> str:
    return _FOLDED.get(kind, kind)


def standing_for(procedure: Procedure, loop: Loop | None, path: str) -> str | None:
    """`path` with the item it starts with replaced by the key that item holds.

    The item is the one of `loop` or of a loop around it, and any other path is returned as it
    is. An item holds a known key only when For loops collect one key into its list: None for
    the item of any other list.
    """
    word, dot, rest = path.partition(".")
    while loop is not None and loop.item != word:
        loop = procedure.parent_loop(loop)
    if loop is None:
        return path
    collected = {each.collect for each in procedure.loops if each.into == loop.items}
    return f"{collected.pop()}{dot}{rest}" if len(collected) == 1 else None


def _declarations(procedure: Procedure) -> Iterator[tuple[int, str, str]]:
    """Every (line, name, type) declared: keys, questions and aggregations."""
    for step in procedure.steps:
        for field in step.produces:
            yield field.line, field.name, field.type
            for ask in step.questions:
                yield ask.line, f"{field.name}.{ask.name}", ask.type
            for each in step.aggregations:
                yield each.line, f"{field.name}.{each.name}", "true_or_false"


def _declared_types(procedure: Procedure) -> dict[str, str]:
    """The folded type of each declared name, the one of its first declaration."""
    types: dict[str, str] = {}
    for _, name, kind in sorted(_declarations(procedure), key=lambda each: each[0]):
        types.setdefault(name, _folded(kind))
    return types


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
