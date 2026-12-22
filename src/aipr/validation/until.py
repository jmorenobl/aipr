"""Checks of the Until condition of a loop; pure, no I/O."""

from dataclasses import replace
from typing import NoReturn

from aipr.errors import ProcedureError, diagnostic
from aipr.model import ANSWER_TYPES, LABELED_TYPES, Loop, Procedure
from aipr.validation.availability import guaranteed_keys, produced_names
from aipr.validation.declarations import no_such_field
from aipr.validation.keys import (
    labeled_decision_answers,
    loop_keys_behind,
    produced_types,
    refuse_header,
)
from aipr.validation.loop_keys import body_keys, is_loop_path, unavailable, unknown_field
from aipr.validation.loop_reads import (
    ANSWER_FIELDS,
    outer_items,
    over_problem,
    plain_until_problem,
    until_field_problem,
    until_problem,
    until_value_problem,
    watched_by_until,
)


def _head_keys(procedure: Procedure, loop: Loop) -> set[str]:
    """What every path to `loop` carries; nothing when its body is not among the steps."""
    return guaranteed_keys(procedure).get(loop.steps[0], set())


def _refuse_until_on_loop_key(procedure: Procedure, loop: Loop) -> NoReturn:
    """A loop key is a plain value, once it is readable where the Until looks at it."""
    body = [procedure.step(name) for name in loop.steps]
    # A step of a nested loop would see the keys of a loop that is not running at this Until.
    point = next((step for step in body if step.loop == loop.name), body[0])
    behind = loop_keys_behind(procedure, point, guaranteed_keys(procedure)[point.name])
    problem = unknown_field(procedure, point, loop.until, behind)
    if problem:
        raise diagnostic(loop.line, f"unknown_field: {problem}")
    if loop.until not in behind | body_keys(procedure, point):
        why = unavailable(procedure, point, loop.until)
        raise diagnostic(loop.line, f"unavailable_key: {why}")
    raise _plain_until_error(loop)


def _plain_until_error(loop: Loop) -> ProcedureError:
    return diagnostic(loop.line, f"{plain_until_problem(loop)}")


def _check_until_key(
    procedure: Procedure, loop: Loop, watched: Loop, types_by_key: dict[str, set[str]]
) -> None:
    """Refuse an Until whose key is not produced or does not fit the way it is tested.

    `watched` is `loop` on the name its Until stands for; messages name it as `loop` writes it.
    """
    if watched.until_key not in types_by_key:
        raise diagnostic(
            loop.line,
            f"unknown_key: {loop.until} is the Until of Loop {loop.name} but no step produces it",
        )
    if watched.until_aggregation:
        # A Decide's or an Aggregate's key has no declared type: its fields are looked up below.
        kind = produced_types(procedure).get(watched.until_key)
        if kind is not None:
            refuse_header(loop, until_field_problem(loop, watched, kind))
        _check_until_aggregation(loop, watched, procedure)
        _check_until_decision_choice(loop, watched, procedure)
        return
    if not types_by_key[watched.until] & set(ANSWER_TYPES):
        raise _plain_until_error(loop)
    labeled = types_by_key[watched.until] & set(LABELED_TYPES)
    if labeled and not loop.until_operator:
        raise _comparison_required(loop, sorted(labeled)[0])


def _check_until_aggregation(loop: Loop, watched: Loop, procedure: Procedure) -> None:
    """Refuse an Until on an aggregation the Aggregate producing the key does not have."""
    producers = [step for step in procedure.steps if watched.until_key in produced_names(step)]
    names = {aggregation.name for step in producers for aggregation in step.aggregations}
    questions = {ask.name: ask.type for step in producers for ask in step.questions}
    if names:
        # Each aggregation is a true_or_false answer (spec 2.5).
        answers, noun = dict.fromkeys(names, "true_or_false"), "aggregation"
    else:
        answers, noun = questions, "question"
    member, _, field = watched.until_aggregation.partition(".")
    _refuse_missing_field(loop, member, set(answers), noun)
    _refuse_field_of_answer(loop, member, field, answers)


def _refuse_field_of_answer(loop: Loop, member: str, field: str, answers: dict[str, str]) -> None:
    """Refuse an Until on a field of a question or an aggregation: the answer is what it tests."""
    if field in ANSWER_FIELDS and answers:
        raise _plain_until_error(loop)
    if field and answers:
        raise diagnostic(
            loop.line, no_such_field(f"{loop.until_key}.{member}", answers[member], field)
        )


def _refuse_missing_field(loop: Loop, field: str, fields: set[str], noun: str) -> None:
    if fields and field not in fields:
        raise diagnostic(loop.line, f"unknown_field: {loop.until_key} has no {noun} {field}")


def _check_until(procedure: Procedure, loop: Loop, types_by_key: dict[str, set[str]]) -> None:
    if is_loop_path(procedure, loop.until):
        _refuse_until_on_loop_key(procedure, loop)
    refuse_header(loop, until_value_problem(procedure, loop))
    watched = replace(loop, until=watched_by_until(procedure, loop))
    if loop.until_key not in outer_items(procedure, loop):
        _check_until_key(procedure, loop, watched, types_by_key)
        refuse_header(loop, until_problem(procedure, loop, _head_keys(procedure, loop)))
    elif watched.until_key in types_by_key:
        # An item is there in every pass; a collected key nothing produces is the Collect's.
        _check_until_key(procedure, loop, watched, types_by_key)


def validate_loop_until(procedure: Procedure) -> None:
    """Refuse a loop header that names a key it cannot read, loop by loop in file order."""
    types_by_key: dict[str, set[str]] = {}
    for step in procedure.steps:
        for field in step.produces:
            types_by_key.setdefault(field.name, set()).add(field.type)
    for loop in sorted(procedure.loops, key=lambda each: each.line):
        if loop.form in ("over", "for"):
            refuse_header(loop, over_problem(procedure, loop, _head_keys(procedure, loop)))
        elif loop.form == "until":
            _check_until(procedure, loop, types_by_key)


def _check_until_decision_choice(loop: Loop, watched: Loop, procedure: Procedure) -> None:
    """Refuse an Until on a choice question of a Decide that does not compare it."""
    if loop.until_operator or watched.until not in labeled_decision_answers(procedure):
        return
    raise _comparison_required(loop, _decision_answer_type(procedure, watched.until))


def _comparison_required(loop: Loop, kind: str) -> ProcedureError:
    return diagnostic(
        loop.line,
        f"comparison_required: {loop.until} is a {kind}, "
        f"so the Until of Loop {loop.name} must compare it with == or !=",
    )


def _decision_answer_type(procedure: Procedure, answer: str) -> str:
    return labeled_decision_answers(procedure).get(answer, "choice")
