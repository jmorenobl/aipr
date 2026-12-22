"""Unit tests of an aggregation over the item of a list a For collected from a plain key."""

import pytest

from aipr.errors import ProcedureError
from aipr.language.parser import parse_procedure
from aipr.validation.aggregations import validate_aggregation_plain_sources

SOURCE = """Procedure claims "Note each claim of a draft, then sum up each note."

Start "Input." {
  claims: list "The claims in the draft."
  Next_Step each
}

For each Over claims As claim, At_Most 3, Collect rating Into ratings {
  Task_Agent rate "How well supported is this claim? {claim}" {
    Read claim
    Produce rating: TYPE "How well supported the claim is."
    Continue
  }

  Next_Step again
}

For again Over ratings As one, At_Most 3, Collect summary Into summaries {
  Aggregate summarize "Whether this one claim is weak." {
    Read one
    Aggregations {
      weak: Any SOURCE
    }
    Produce summary
    Continue
  }

  Next_Step end
}

End "The summaries." {
  Read summaries
}
"""


def _procedure(kind: str, source: str) -> str:
    return SOURCE.replace("TYPE", kind).replace("SOURCE", source)


def test_aggregation_over_the_item_of_a_list_of_collected_strings_is_plain() -> None:
    procedure = parse_procedure(_procedure("string", "one"))
    with pytest.raises(
        ProcedureError,
        match=r"procedure\.aip:22: error condition_on_plain_value: "
        r"one is not an answer and cannot be aggregated",
    ):
        validate_aggregation_plain_sources(procedure)


def test_aggregation_over_a_field_of_the_item_of_a_list_of_collected_strings_is_plain() -> None:
    procedure = parse_procedure(_procedure("string", "one.text"))
    with pytest.raises(
        ProcedureError,
        match=r"procedure\.aip:22: error condition_on_plain_value: "
        r"one\.text is not an answer and cannot be aggregated",
    ):
        validate_aggregation_plain_sources(procedure)


def test_aggregation_over_the_item_of_a_list_of_collected_answers_is_not_plain() -> None:
    validate_aggregation_plain_sources(parse_procedure(_procedure("true_or_false", "one")))
