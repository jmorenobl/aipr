"""What the steps of a procedure produce, as several checks see it; pure, no I/O."""

from collections.abc import Callable, Iterator, Mapping

from aipr.errors import diagnostic
from aipr.model import LABELED_TYPES, Aggregation, Field, Loop, Procedure, Step
from aipr.validation.declarations import standing_for
from aipr.validation.loop_keys import exited_keys, keys_behind


def _end_keys(procedure: Procedure, end: Step) -> set[str]:
    """The exit keys End may read even if only some paths leave their loop."""
    return exited_keys(
        [loop for loop in procedure.loops if not _hidden_by_for(procedure, loop, end)]
    )


def _hidden_by_for(procedure: Procedure, loop: Loop, step: Step) -> bool:
    """A For pass leaves nothing behind, so the loops inside it have no iterations outside it."""
    parent = procedure.parent_loop(loop)
    while parent is not None:
        if parent.form == "for" and step.name not in parent.steps:
            return True
        parent = procedure.parent_loop(parent)
    return False


def repeated_in_a_step[Named: (Field, Aggregation)](
    procedure: Procedure, named_in: Callable[[Step], tuple[Named, ...]]
) -> Iterator[tuple[Step, Named]]:
    """Every entry of a step that takes the name of an earlier entry of that step."""
    for step in procedure.steps:
        seen: set[str] = set()
        for entry in named_in(step):
            if entry.name in seen:
                yield step, entry
            seen.add(entry.name)


def loop_keys_behind(procedure: Procedure, step: Step, guaranteed: set[str]) -> set[str]:
    """The loop keys of the exits `step` may count on, given what every path to it carries."""
    behind = keys_behind(procedure, guaranteed)
    return behind | _end_keys(procedure, step) if step.kind == "end" else behind


def through_into_lists[Value](
    procedure: Procedure, by_name: Mapping[str, Value]
) -> dict[str, Value]:
    """`by_name` with each entry again under the Into list of every For that collects its key.

    `<key>` and `<key>.<field>` come back as `<list>` and `<list>.<field>`. A list that an outer
    For collects stands for its entries again, so a list of lists is followed all the way out.
    """
    found = dict(by_name)
    pending: Mapping[str, Value] = by_name
    while pending:
        fresh = {
            f"{loop.into}{dot}{rest}": value
            for loop in procedure.loops
            if loop.into
            for name, value in pending.items()
            for key, dot, rest in [name.partition(".")]
            if key == loop.collect
        }
        pending = {name: value for name, value in fresh.items() if name not in found}
        found.update(fresh)
    return found


def produced_types(procedure: Procedure) -> dict[str, str]:
    """The declared type of each key a step other than an Aggregate or a Decide produces."""
    return {
        field.name: field.type
        for step in procedure.steps
        if step.kind not in ("aggregate", "decide")
        for field in step.produces
    }


def refuse_header(loop: Loop, problem: str) -> None:
    if problem:
        raise diagnostic(loop.line, f"{problem}")


def aggregation_sources(procedure: Procedure) -> set[str]:
    return {
        f"{field.name}.{aggregation.name}"
        for step in procedure.steps
        if step.kind == "aggregate"
        for field in step.produces
        for aggregation in step.aggregations
    }


def standing_sources(procedure: Procedure) -> Iterator[tuple[Aggregation, str | None]]:
    """Each aggregation with the path its source stands for.

    An item the source starts with is the key that item holds (`standing_for`): None when it
    holds no known key.
    """
    for step in procedure.steps:
        loop = procedure.find_loop(step.loop)
        for aggregation in step.aggregations:
            yield aggregation, standing_for(procedure, loop, aggregation.source)


def labeled_decision_answers(procedure: Procedure) -> dict[str, str]:
    """The type of each `<decision>.<question>` labeled answer, also through For lists."""
    direct = {
        f"{field.name}.{ask.name}": ask.type
        for step in procedure.steps
        if step.kind == "decide"
        for field in step.produces
        for ask in step.questions
        if ask.type in LABELED_TYPES
    }
    return through_into_lists(procedure, direct)
