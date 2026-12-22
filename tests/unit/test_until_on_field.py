"""Unit tests of an Until on a field of a key that a Start or a Task_Agent declares."""

import pytest

from aipr.errors import ProcedureError
from aipr.language.parser import parse_procedure
from aipr.validation.until import validate_loop_until

SOURCE = """Procedure queue "Work on it until it is ready."

Start "Input." {
  ticket: KIND "The ticket."
  Next_Step work
}

Loop work Until UNTIL, At_Most 2, Else_Exit {
  Task_Agent sort "Work on the ticket: {ticket}" {
    Read ticket
    Produce note: string "What was done."
    Continue
  }

  Next_Step end
}

End "The ticket." {
  Read ticket
}
"""

PLAIN = "condition_on_plain_value: {} is the Until of Loop work but it is a plain value"
NOT_AN_ANSWER = "unknown_field: ticket is {} and has no field ready"
ANSWER_LACKS = "unknown_field: ticket is a {} answer; its fields are value and confidence"


def _problem(kind: str, until: str) -> str:
    procedure = parse_procedure(SOURCE.replace("KIND", kind).replace("UNTIL", until))
    with pytest.raises(ProcedureError) as raised:
        validate_loop_until(procedure)
    return str(raised.value)


@pytest.mark.parametrize("kind", ["list", "array"])
def test_any_field_of_a_list_is_a_plain_value(kind: str) -> None:
    expected = f"procedure.aip:8: error {PLAIN.format('ticket.ready')}"
    assert _problem(kind, "ticket.ready") == expected


@pytest.mark.parametrize(
    ("kind", "described"),
    [("string", "a string"), ("integer", "an integer"), ("object", "an object")],
)
def test_a_key_that_is_no_answer_has_no_field(kind: str, described: str) -> None:
    expected = f"procedure.aip:8: error {NOT_AN_ANSWER.format(described)}"
    assert _problem(kind, "ticket.ready") == expected


ANSWERS = ["true_or_false", "choice [calm, angry]", "score [low, high]"]


@pytest.mark.parametrize("kind", ANSWERS)
@pytest.mark.parametrize("field", ["value", "confidence"])
def test_the_value_and_confidence_of_an_answer_are_plain_values(kind: str, field: str) -> None:
    until = f"ticket.{field}"
    assert _problem(kind, until) == f"procedure.aip:8: error {PLAIN.format(until)}"


@pytest.mark.parametrize("kind", ANSWERS)
def test_any_other_field_is_one_an_answer_does_not_have(kind: str) -> None:
    expected = ANSWER_LACKS.format(kind.partition(" ")[0])
    assert _problem(kind, "ticket.ready") == f"procedure.aip:8: error {expected}"
