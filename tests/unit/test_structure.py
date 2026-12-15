import pytest

from aipr.errors import ProcedureError
from aipr.parser import parse_procedure
from aipr.structure import validate_structure

WITHOUT_START = """
Procedure hello "Say hello."

Task_Agent greet "Say hello." {
  Produce greeting: string "The greeting."
  Next_Step end
}

End "The greeting." {
  Read greeting
}
"""

START = """
Start {
  Next_Step greet
}
"""


def test_a_procedure_without_start_is_missing_start() -> None:
    with pytest.raises(ProcedureError) as raised:
        validate_structure(parse_procedure(WITHOUT_START))

    assert str(raised.value) == "error missing_start: the procedure has no Start"


def test_a_procedure_with_a_start_is_accepted() -> None:
    validate_structure(parse_procedure(WITHOUT_START + START))
