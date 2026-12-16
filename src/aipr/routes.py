"""What a Route may read and the branches it must name; pure, no I/O."""

from collections.abc import Iterator

from aipr.declarations import disputed_names, standing_for
from aipr.errors import ProcedureError
from aipr.loop_keys import is_loop_path
from aipr.model import ANSWER_TYPES, Field, Procedure, Step

_BOOLEAN_VALUES = ("true", "false")


def answer_values(procedure: Procedure) -> dict[str, tuple[str, ...]]:
    """Every answer of a procedure with the values it can take, in the order declared."""
    return {answer: values for step in procedure.steps for answer, values in _answers_of_step(step)}


def _answers_of_step(step: Step) -> Iterator[tuple[str, tuple[str, ...]]]:
    """The answers one step gives; a Decide and an Aggregate give them as fields of their key."""
    for field in step.produces:
        if step.kind == "decide":
            yield from ((f"{field.name}.{ask.name}", ask.answer_labels) for ask in step.questions)
        elif step.kind == "aggregate":
            yield from ((f"{field.name}.{agg.name}", _BOOLEAN_VALUES) for agg in step.aggregations)
        elif field.type in ANSWER_TYPES:
            yield field.name, _declared_values(field)


def _declared_values(field: Field) -> tuple[str, ...]:
    return _BOOLEAN_VALUES if field.type == "true_or_false" else field.labels


def _route_reads(procedure: Procedure) -> Iterator[tuple[Step, str, str]]:
    """Every read of a Route as written, and the name it stands for.

    The second is empty, which names no answer, for an item that holds no known key.
    """
    for step in procedure.steps:
        if step.kind == "route":
            loop = procedure.find_loop(step.loop)
            for key in step.reads:
                yield step, key, standing_for(procedure, loop, key) or ""


def validate_route_branches(procedure: Procedure) -> None:
    """Refuse a Route whose branches are not exactly the values of the answer it reads.

    A read that is no answer is left to the later checks, which know why it is not; so is one
    whose declarations disagree, which has no one list of values.
    """
    answers = answer_values(procedure)
    judged = answers.keys() - disputed_names(procedure)
    for step, key, stood in _route_reads(procedure):
        if stood in judged and not is_loop_path(procedure, key):
            _refuse_wrong_branches(step, key, answers[stood])
            _refuse_missing_branches(step, key, answers[stood])


def _refuse_wrong_branches(step: Step, key: str, values: tuple[str, ...]) -> None:
    """Report every branch for a value the answer cannot take, at once."""
    wrong = [
        (label, line)
        for (label, _), line in zip(step.branches, step.branch_lines, strict=True)
        if label not in values
    ]
    if not wrong:
        return
    named = ", ".join(label for label, _ in wrong)
    verdict = ("is not a label", "are not labels")[len(wrong) > 1]
    raise ProcedureError(
        f"procedure.aip:{wrong[0][1]}: error unknown_label: "
        f"{named} {verdict} of {key} ({', '.join(values)})"
    )


def _refuse_missing_branches(step: Step, key: str, values: tuple[str, ...]) -> None:
    covered = {label for label, _ in step.branches}
    missing = [value for value in values if value not in covered]
    if missing:
        raise ProcedureError(
            f"procedure.aip:{step.reads_line}: error missing_branch: {step.name} "
            f"has no branch for {', '.join(missing)} of {key}"
        )


def validate_route_reads(procedure: Procedure) -> None:
    """Refuse a Route that reads something other than an answer."""
    answers = answer_values(procedure)
    for step, key, stood in _route_reads(procedure):
        if stood not in answers:
            raise ProcedureError(
                f"procedure.aip:{step.reads_line}: error condition_on_plain_value: "
                f"{key} is not an answer and a Route cannot branch on it"
            )
