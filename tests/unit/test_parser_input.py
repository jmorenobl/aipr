"""Input: an input of Start, and Read in every other step."""

import pytest

from aipr.errors import ProcedureError
from aipr.language.parser import parse_procedure
from aipr.model import Field, Procedure

PROCEDURE = """Procedure greet "Greet someone."
Start "Input." {{
  {start}
  Next_Step hello
}}
Task_Agent hello "Greet." {{
  {step}
  Produce greeting: string
  Next_Step end
}}
End "The greeting." {{
  Read greeting
}}
"""


def parse(start: str = "name: string", step: str = "Read name") -> Procedure:
    return parse_procedure(PROCEDURE.format(start=start, step=step))


@pytest.mark.parametrize("word", ["Input", "input", "INPUT"])
def test_input_in_start_declares_an_input_with_its_line(word: str) -> None:
    start = parse(start=f'{word} tone: choice [calm, angry] "A tone."').steps[0]
    assert start.produces == (Field("tone", "choice", "A tone.", ("calm", "angry"), 3),)
    assert start.reads == ()


@pytest.mark.parametrize("word", ["Input", "input", "INPUT"])
def test_input_outside_start_reads_keys(word: str) -> None:
    step = parse(step=f"{word} name, formal").steps[1]
    assert step.reads == ("name", "formal")
    assert step.reads_line == 7


def test_a_field_of_start_may_be_called_input() -> None:
    start = parse(start="input: string", step="Read input").steps[0]
    assert [field.name for field in start.produces] == ["input"]


def test_an_input_without_a_type_is_a_syntax_error() -> None:
    with pytest.raises(ProcedureError, match="expected ':' after 'name'"):
        parse(start="Input name")


def test_read_does_not_go_before_an_input_of_start() -> None:
    with pytest.raises(ProcedureError, match="syntax_error"):
        parse(start="Read name: string")
