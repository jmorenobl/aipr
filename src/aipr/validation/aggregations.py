"""Checks of aggregations: their sources, bars and confidence; pure, no I/O."""

from collections.abc import Iterable

from aipr.declarations import no_such_field, standing_for
from aipr.errors import diagnostic
from aipr.loop_keys import is_loop_path
from aipr.loop_reads import ANSWER_FIELDS, watched_by_until
from aipr.model import ANSWER_TYPES, KIND_NAMES, LIST_TYPES, Procedure
from aipr.routes import answer_values
from aipr.validation.keys import (
    aggregation_sources,
    produced_types,
    repeated_in_a_step,
    standing_sources,
    through_into_lists,
)


def _answer_keys_of(procedure: Procedure, kind: str) -> set[str]:
    return {
        field.name
        for step in procedure.steps
        if step.kind == kind
        for field in step.produces
        if field.type in ANSWER_TYPES
    }


def _agent_answer_keys(procedure: Procedure) -> set[str]:
    keys = _answer_keys_of(procedure, "agent")
    return set(through_into_lists(procedure, dict.fromkeys(keys)))


def _whole_aggregate_culprits(procedure: Procedure) -> dict[str, str]:
    """For each whole Aggregate key, its first aggregation written as `<key>.<aggregation>`."""
    return {
        field.name: f"{field.name}.{step.aggregations[0].name}"
        for step in procedure.steps
        if step.kind == "aggregate" and step.aggregations
        for field in step.produces
    }


def _answers_without_confidence(procedure: Procedure) -> tuple[tuple[set[str], str, str], ...]:
    """The answer keys that carry no probability or confidence, with their code and description."""
    return (
        (_agent_answer_keys(procedure), "confidence_on_agent_answer", "an agent's answer"),
        (_answer_keys_of(procedure, "start"), "confidence_on_input", "an input"),
        (aggregation_sources(procedure), "confidence_on_aggregate", "an aggregation"),
    )


def _barred_sources(procedure: Procedure) -> list[tuple[int, str, str]]:
    """Every aggregation and Until that carries a probability bar.

    Each is (line, the name it asks about, the name as written).
    """
    barred = [
        (aggregation.line, stood or "", aggregation.source)
        for aggregation, stood in standing_sources(procedure)
        if aggregation.bar is not None
    ]
    barred += [
        (loop.line, watched_by_until(procedure, loop), loop.until)
        for loop in procedure.loops
        if loop.form == "until" and loop.until_bar
    ]
    return barred


def validate_aggregation_bars(procedure: Procedure) -> None:
    """Refuse a probability bar on an answer that an agent produced: it carries no probability."""
    unbarrable = _answers_without_confidence(procedure)
    whole = _whole_aggregate_culprits(procedure)
    for line, source, written in _barred_sources(procedure):
        culprit = whole.get(source, source)
        name = written if culprit == source else culprit
        for keys, code, description in unbarrable:
            if culprit in keys:
                raise diagnostic(
                    line, f"{code}: {name} is {description} and has no probability to bar"
                )


def validate_confidence_checks(procedure: Procedure) -> None:
    """Refuse a Confidence_Below on an answer that carries no confidence."""
    unchecked = _answers_without_confidence(procedure)
    for step in (s for s in procedure.steps if s.confidence_below is not None):
        loop = procedure.find_loop(step.loop)
        for key in step.reads:
            stood = standing_for(procedure, loop, key)
            for keys, code, description in unchecked:
                if stood in keys:
                    raise diagnostic(
                        step.confidence_line,
                        f"{code}: {key} is {description} and has no confidence to check",
                    )


def validate_unique_aggregations(procedure: Procedure) -> None:
    """Refuse an Aggregate step that names two aggregations alike."""
    for step, aggregation in repeated_in_a_step(procedure, lambda step: step.aggregations):
        raise diagnostic(
            aggregation.line,
            f"duplicate_aggregation: "
            f"the aggregation {aggregation.name} is already named in {step.name}",
        )


def validate_aggregations_present(procedure: Procedure) -> None:
    """Refuse an Aggregate step without an Aggregations block or without a Produce key."""
    for step in procedure.steps:
        if step.kind not in ("aggregate", "decide"):
            continue
        label = KIND_NAMES[step.kind]
        if step.kind == "aggregate" and not step.aggregations:
            raise diagnostic(
                step.line, f"missing_clause: Aggregate {step.name} has no aggregations"
            )
        if step.kind == "decide" and not step.questions:
            raise diagnostic(step.line, f"missing_clause: Decide {step.name} asks no question")
        if not step.produces:
            raise diagnostic(step.line, f"missing_clause: {label} {step.name} names no key")


def _read_covers(read: str, source: str) -> bool:
    """Whether a Read names the source itself or the key the source is a part of."""
    return source == read or source.startswith(f"{read}.")


def validate_aggregation_sources_read(procedure: Procedure) -> None:
    """Refuse an aggregation whose source key the Aggregate step does not Read."""
    for step in procedure.steps:
        for aggregation in step.aggregations:
            if not any(_read_covers(read, aggregation.source) for read in step.reads):
                raise diagnostic(
                    aggregation.line,
                    f"source_not_read: the source {aggregation.source} is not in Read",
                )


def _plain_keys(procedure: Procedure) -> set[str]:
    """Keys holding something other than an answer: plain values, lists, and so on."""
    plain = {
        field.name
        for step in procedure.steps
        if step.kind not in ("decide", "aggregate")
        for field in step.produces
        if field.type not in ANSWER_TYPES
    }
    return set(through_into_lists(procedure, dict.fromkeys(plain)))


def _members_by_key(procedure: Procedure) -> dict[str, tuple[str, dict[str, str]]]:
    """What a source may name after each decision or Aggregate key: the noun and each member's type.

    A decision's questions, also under a For's Into list; an Aggregate's aggregations, each a
    true_or_false answer (spec 2.5).
    """
    members: dict[str, tuple[str, dict[str, str]]] = {}
    for step in procedure.steps:
        for field in step.produces:
            if step.kind == "decide":
                members[field.name] = ("question", {ask.name: ask.type for ask in step.questions})
            elif step.kind == "aggregate":
                names = {each.name: "true_or_false" for each in step.aggregations}
                members[field.name] = ("aggregation", names)
    questions = {key: member for key, member in members.items() if member[0] == "question"}
    return members | through_into_lists(procedure, questions)


def _key_types(procedure: Procedure) -> dict[str, str]:
    """The declared type of each other key, also a For's Into list when it collects an answer."""
    produced = produced_types(procedure)
    answers = {key: kind for key, kind in produced.items() if kind in ANSWER_TYPES}
    return produced | through_into_lists(procedure, answers)


def _source_path_problem(
    source: str,
    written: str,
    members: dict[str, tuple[str, dict[str, str]]],
    key_types: dict[str, str],
) -> str:
    """What a source names that its key does not have, in the words of a Read; "" if nothing.

    `source` is the path with an item replaced by the key it holds; the message names the
    source as `written`. A field through a list is left to `validate_aggregation_plain_sources`.
    """
    base, _, rest = source.partition(".")
    name = written.partition(".")[0]
    if base in members and rest:
        noun, types = members[base]
        member, _, rest = rest.partition(".")
        if member not in types:
            return f"unknown_field: {name} has no {noun} {member}"
        name, kind = f"{name}.{member}", types[member]
    else:
        kind = key_types.get(base, "")
    field = rest.partition(".")[0]
    if not field or not kind or kind in LIST_TYPES:
        return ""
    if kind in ANSWER_TYPES and field in ANSWER_FIELDS:
        return ""
    return no_such_field(name, kind, field)


def validate_aggregation_source_paths(procedure: Procedure) -> None:
    """Refuse an aggregation over a question, an aggregation or a field its key does not have."""
    members, key_types = _members_by_key(procedure), _key_types(procedure)
    for aggregation, stood in standing_sources(procedure):
        written = aggregation.source
        if problem := _source_path_problem(stood or written, written, members, key_types):
            raise diagnostic(aggregation.line, problem)


def _is_inside_answer(answers: Iterable[str], source: str) -> bool:
    """Whether `source` goes past an answer into its value or confidence, as in ok.value."""
    base, _, field = source.rpartition(".")
    return field in ANSWER_FIELDS and base in answers


def validate_aggregation_plain_sources(procedure: Procedure) -> None:
    """Refuse an aggregation over a value that is not an answer, or over a field of one."""
    plain = _plain_keys(procedure)
    answers = through_into_lists(procedure, answer_values(procedure))
    for aggregation, stood in standing_sources(procedure):
        # An item is judged as the key it holds: an item that holds none is no answer.
        if (
            stood is None
            or stood.partition(".")[0] in plain
            or is_loop_path(procedure, stood)
            or _is_inside_answer(answers, stood)
        ):
            raise diagnostic(
                aggregation.line,
                f"condition_on_plain_value: "
                f"{aggregation.source} is not an answer and cannot be aggregated",
            )
