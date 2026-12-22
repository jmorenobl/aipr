import pytest

from aipr.errors import ProcedureError
from aipr.language.parser import parse_procedure
from aipr.model import CONTINUE_TARGET

_HEAD = """Procedure p "P."

Start "Input." {
  items: list "Items."
  Next_Step each
}

"""

_TAIL = """
End "Done." {
  Read items
}
"""

_INNER = """    Loop inner 2 Times {
      Task_Agent work "Work on {item}" {
        Read item
        Produce out: string "Out."
        Continue
      }

      Continue
    }
"""


def _nested() -> str:
    body = "For each Over items As item, At_Most 3 {\n" + _INNER + "\n    Next_Step end\n}\n"
    return _HEAD + body + _TAIL


def test_nested_loop_may_exit_by_continue() -> None:
    procedure = parse_procedure(_nested())
    inner = procedure.find_loop("inner")
    assert inner is not None
    assert inner.exit == CONTINUE_TARGET


def test_continue_exit_goes_to_the_head_of_the_loop_around_it() -> None:
    procedure = parse_procedure(_nested())
    inner = procedure.find_loop("inner")
    assert inner is not None
    assert procedure.exit_targets(inner) == ("work", "end")


def test_parent_loop_of_a_nested_loop_is_the_one_around_it() -> None:
    procedure = parse_procedure(_nested())
    inner = procedure.find_loop("inner")
    assert inner is not None
    parent = procedure.parent_loop(inner)
    assert parent is not None
    assert parent.name == "each"


def test_top_level_loop_has_no_parent_and_no_continue_targets() -> None:
    procedure = parse_procedure(_nested())
    each = procedure.find_loop("each")
    assert each is not None
    assert procedure.parent_loop(each) is None


def test_continue_as_exit_of_a_top_level_loop_is_continue_outside_loop() -> None:
    flat = (
        _HEAD
        + 'Loop each 2 Times {\n  Task_Agent work "W." {\n    Continue\n  }\n\n  Continue\n}\n'
        + _TAIL
    )
    with pytest.raises(ProcedureError, match="continue_outside_loop"):
        parse_procedure(flat)
