import pytest

from aipr.errors import ProcedureError
from aipr.language.parser import parse_procedure
from aipr.model import Procedure, Step
from aipr.validation.config import validate_requires_declared

SCRIPTS = (Step("a", "start"), Step("loud", "script", line=8), Step("quiet", "script", line=12))


def test_execute_without_requires_is_reported_once_at_the_first_execute() -> None:
    with pytest.raises(ProcedureError, match=r"procedure\.aip:8: error missing_requires: .*loud"):
        validate_requires_declared(Procedure("p", SCRIPTS))


def test_execute_with_requires_is_accepted() -> None:
    validate_requires_declared(Procedure("p", SCRIPTS, requires=(("python", "3.10"),)))


def test_requires_without_execute_is_accepted() -> None:
    validate_requires_declared(Procedure("p", (Step("a", "start"),)))


def test_header_requires_is_parsed_in_lower_case() -> None:
    source = (
        'Procedure p "d."\n  REQUIRES PYTHON 3.10\n\nStart "s." {\n  Next_Step end\n}\n\n'
        'End "e." {\n}\n'
    )
    assert parse_procedure(source).requires == (("python", "3.10"),)
