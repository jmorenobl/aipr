"""Parsing and validation of the Aggregate step."""

import pytest

from aipr.errors import ProcedureError
from aipr.model import Aggregation
from aipr.parser import parse_procedure
from aipr.validator import validate_reads, validate_reads_available

AGGREGATE = """\
Procedure p "d."

Start "Input." {
  passed: true_or_false "Whether."
  Next_Step tally
}

Aggregate tally "Count." {
  Read passed
  Aggregations {
    all_pass: ALL passed
    sure: Any passed == true w/ Prob 0.5
  }
  Produces summary
  Next_Step end
}

End "Done." {
  Read summary
}
"""


def test_aggregate_step_keeps_its_aggregations() -> None:
    step = parse_procedure(AGGREGATE).step("tally")

    assert step.kind == "aggregate"
    assert step.aggregations == (
        Aggregation("all_pass", "all", "passed", line=11),
        Aggregation("sure", "any", "passed", "==", "true", 0.5, line=12),
    )


def test_aggregate_produces_its_key_without_a_type() -> None:
    step = parse_procedure(AGGREGATE).step("tally")

    assert [(f.name, f.type) for f in step.produces] == [("summary", "aggregate")]


def test_a_read_of_an_aggregation_is_known_after_the_aggregate() -> None:
    procedure = parse_procedure(AGGREGATE.replace("Read summary", "Read summary.sure"))

    validate_reads(procedure)
    validate_reads_available(procedure)


def test_a_read_of_a_missing_aggregation_is_unknown_field() -> None:
    procedure = parse_procedure(AGGREGATE.replace("Read summary", "Read summary.nope"))

    with pytest.raises(ProcedureError, match="unknown_field"):
        validate_reads(procedure)


def test_an_aggregation_line_that_does_not_parse_is_unknown_key() -> None:
    with pytest.raises(ProcedureError, match=r"procedure\.aip:11: error unknown_key"):
        parse_procedure(AGGREGATE.replace("all_pass: ALL passed", "all_pass passed"))
