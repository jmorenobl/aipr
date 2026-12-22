import pytest

from aipr.errors import ProcedureError
from aipr.language.parser import parse_procedure
from aipr.validation.reads import validate_collect

_SOURCE = """Procedure p "P."

Start "S." {
  items: list "I."
  Next_Step each
}

For each Over items As item, At_Most 5, Collect remark Into remarks {
  Loop fix 2 Times {
    Task_Agent check "C." {
      Produce ok: true_or_false "O."
      Continue
    }

    Next_Step note
  }

  Task_Agent note "N." {
    Produce remark: string "R."
    Continue
  }

  Next_Step end
}

End "E." {
  Read remarks
}
"""

_NESTED = """Procedure p "P."

Start "S." {{
  items: list "I."
  Next_Step each
}}

For each Over items As item, At_Most 5, Collect {key} Into all {{
  {inner} {{
    Task_Agent draft "D." {{
      Produce reply: string "R."
      {leave}
    }}

    Continue
  }}

  Next_Step end
}}

End "E." {{
  Read all
}}
"""

_FOR = "For sub Over item As part, At_Most 5, Collect reply Into replies"
_UNTIL = "Loop sub Until done, At_Most 2"


def test_collect_ignores_the_continue_of_a_nested_loop_step() -> None:
    validate_collect(parse_procedure(_SOURCE))


@pytest.mark.parametrize(
    ("key", "inner"),
    [
        pytest.param("replies", _FOR, id="the Into list of a nested For"),
        pytest.param("reply", "Loop sub 2 Times", id="what a nested Times wrote"),
    ],
)
def test_collect_accepts_what_a_nested_loop_leaves(key: str, inner: str) -> None:
    validate_collect(parse_procedure(_NESTED.format(key=key, inner=inner, leave="Continue")))


def test_collect_refuses_what_only_a_pass_of_a_nested_for_wrote() -> None:
    source = _NESTED.format(key="reply", inner=_FOR, leave="Continue")
    with pytest.raises(ProcedureError, match="unavailable_key: reply is collected by For each"):
        validate_collect(parse_procedure(source))


def test_collect_sees_the_step_that_ends_a_nested_until() -> None:
    source = _NESTED.format(key="reply", inner=_UNTIL, leave="Continue")
    validate_collect(parse_procedure(source))
