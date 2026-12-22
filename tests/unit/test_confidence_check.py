import pytest

from aipr.errors import ProcedureError
from aipr.execution.executors import execute_route
from aipr.language.parser import parse_procedure
from aipr.model import Step

PROCEDURE = """Procedure p "x"

Start "Input." {
  message: string "m"
  Next_Step measure
}

Execute measure "Measure." {
  Read message
  Run_Script scripts/measure.py
  Produce tone: choice [angry, calm] "t"
  Next_Step by_tone
}

Route by_tone "Route." {
  Read tone
  angry -> end
  Confidence_Below 0.9 -> end
  calm -> end
}

End "Done." {
  Read tone
}
"""


def _route() -> Step:
    return Step(
        "r",
        "route",
        reads=("tone",),
        branches=(("calm", "a"), ("angry", "b")),
        confidence_below=0.9,
        confidence_target="c",
    )


def test_parser_reads_the_confidence_check() -> None:
    route = parse_procedure(PROCEDURE).step("by_tone")

    assert (route.confidence_below, route.confidence_target) == (0.9, "end")
    assert route.confidence_line == 18
    assert len(route.branches) == 2


def test_parser_refuses_a_confidence_check_without_target() -> None:
    text = PROCEDURE.replace("Confidence_Below 0.9 -> end", "Confidence_Below 0.9")

    with pytest.raises(ProcedureError, match=r"syntax_error.*Confidence_Below"):
        parse_procedure(text)


def test_parser_refuses_a_confidence_target_that_does_not_exist() -> None:
    text = PROCEDURE.replace("Confidence_Below 0.9 -> end", "Confidence_Below 0.9 -> nowhere")

    with pytest.raises(ProcedureError, match="unknown_step: nowhere"):
        parse_procedure(text)


def test_route_follows_the_check_when_confidence_is_below_the_bar() -> None:
    outcome = execute_route(_route(), {"tone": {"value": "calm", "confidence": 0.5}})

    assert outcome.next_step == "c"
    assert outcome.extra == {
        "check": {"below": 0.9, "confidence": 0.5, "fired": True, "reason": "below"},
        "value": None,
        "to": "c",
    }


def test_route_follows_the_check_when_the_answer_has_no_confidence() -> None:
    outcome = execute_route(_route(), {"tone": "calm"})

    assert outcome.next_step == "c"
    assert outcome.extra == {
        "check": {"below": 0.9, "confidence": None, "fired": True, "reason": "absent"},
        "value": None,
        "to": "c",
    }


def test_route_follows_the_branch_when_confidence_is_enough() -> None:
    outcome = execute_route(_route(), {"tone": {"value": "calm", "confidence": 0.95}})

    assert outcome.next_step == "a"
    assert outcome.extra == {
        "check": {"below": 0.9, "confidence": 0.95, "fired": False},
        "value": "calm",
        "to": "a",
    }


def test_route_without_check_records_none() -> None:
    step = Step("r", "route", reads=("tone",), branches=(("calm", "a"),))

    assert execute_route(step, {"tone": "calm"}).extra == {"value": "calm", "to": "a"}
