"""Unit tests of an Until on a field of a question of a decision."""

import pytest

from aipr.errors import ProcedureError
from aipr.language.parser import parse_procedure
from aipr.validation.until import validate_loop_until

SOURCE = """Procedure queue "Work on a ticket."

Start "Input." {
  ticket: string "The ticket."
  Next_Step work
}

Loop work Until UNTIL, At_Most 2, Else_Exit {
  Decide check "Check the ticket." {
    Read ticket
    Answer_Questions {
      ready: true_or_false "Is the ticket ready?"
    }
    Produce verdict
    Continue
  }

  Next_Step end
}

End "The ticket." {
  Read ticket
}
"""


def _refusal(until: str) -> str:
    procedure = parse_procedure(SOURCE.replace("UNTIL", until))
    with pytest.raises(ProcedureError) as caught:
        validate_loop_until(procedure)
    return str(caught.value).removeprefix("procedure.aip:8: error ")


@pytest.mark.parametrize("field", ["value", "confidence"])
def test_until_on_a_field_of_a_decision_answer_is_a_plain_value(field: str) -> None:
    message = _refusal(f"verdict.ready.{field}")
    assert message.startswith(f"condition_on_plain_value: verdict.ready.{field} is the Until")


def test_until_on_a_missing_question_with_a_field_names_the_question() -> None:
    assert _refusal("verdict.done.value") == "unknown_field: verdict has no question done"


def test_until_on_an_unknown_field_of_an_answer_lists_its_fields() -> None:
    assert _refusal("verdict.ready.checked") == (
        "unknown_field: verdict.ready is a true_or_false answer; "
        "its fields are value and confidence"
    )
