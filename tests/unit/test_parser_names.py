"""The parser and the named strings of a procedure."""

import pytest

from aipr.errors import ProcedureError
from aipr.parser import parse_procedure

PROCEDURE = """Procedure p "x"
Start "in" {
  Next_Step end
}
End "out" {
}
"""
ONCE = 'text = "one"\n'


@pytest.mark.parametrize(
    ("source", "line", "first"),
    [
        (ONCE + ONCE + PROCEDURE, 2, 1),
        (ONCE + PROCEDURE + ONCE, 8, 1),
        (ONCE + ONCE + ONCE + PROCEDURE, 2, 1),
        ('other = "x"\n' + ONCE + PROCEDURE + ONCE, 9, 2),
        ('text = "one" text = "two"\n' + PROCEDURE, 1, 1),
    ],
)
def test_second_definition_of_a_name_is_duplicate_name(source: str, line: int, first: int) -> None:
    with pytest.raises(ProcedureError) as raised:
        parse_procedure(source)

    assert str(raised.value) == (
        f"procedure.aip:{line}: error duplicate_name: "
        f"text is already a named string, defined on line {first}"
    )


def test_names_that_differ_only_in_case_are_two_names() -> None:
    source = ONCE + 'Text = "two"\n' + PROCEDURE

    assert parse_procedure(source).name == "p"
