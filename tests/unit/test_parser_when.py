"""When: the optional word before a branch."""

import pytest

from aipr.errors import ProcedureError
from aipr.language.parser import parse_procedure
from aipr.model import Step

PROCEDURE = """Procedure triage "Classify."
Start "Input." {{
  tone: choice [angry, calm]
  Next_Step by_tone
}}
Route by_tone "Branch." {{
  Read tone
  {branches}
}}
End "The tone." {{
  Read tone
}}
"""


def route(branches: str) -> Step:
    return parse_procedure(PROCEDURE.format(branches=branches)).steps[1]


@pytest.mark.parametrize("word", ["When", "when", "WHEN"])
def test_when_adds_a_branch_at_the_line_of_the_when(word: str) -> None:
    step = route(f"{word}\n  angry -> end\n  calm -> end")

    assert step.branches == (("angry", "end"), ("calm", "end"))
    assert step.branch_lines == (8, 10)


@pytest.mark.parametrize("label", ["when", "When"])
def test_a_label_may_be_called_when(label: str) -> None:
    assert route(f"{label} -> end").branches == ((label, "end"),)


def test_when_may_go_before_a_label_called_when() -> None:
    assert route("When when -> end").branches == (("when", "end"),)


@pytest.mark.parametrize(
    ("branches", "message"),
    [
        ("When angry\n end", "8: error syntax_error: expected '->' after 'angry', got 'end'"),
        ("When\n {", "8: error syntax_error: expected a value after 'When', got '{'"),
        ("When angry ->\n }", "8: error syntax_error: expected a step after '->', got '}'"),
    ],
)
def test_an_incomplete_when_is_a_syntax_error_at_its_line(branches: str, message: str) -> None:
    with pytest.raises(ProcedureError) as raised:
        route(branches)

    assert str(raised.value) == f"procedure.aip:{message}"
