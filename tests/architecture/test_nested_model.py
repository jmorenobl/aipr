"""A nested loop knows the loop that holds it.

Rule (lictor.json, the scoped hint of nested loops, «Modelo»): a nested loop knows the loop
that holds it, as each body step knows its loop. The parser stores it in the Loop node; nothing
works it out again from line numbers.
"""

import dataclasses
import importlib
from typing import Any

import pytest

NESTED = """\
Procedure polish "Nested."

Start "Input." {
  draft: string "A draft."
  Next_Step outer
}

Loop outer Until done, At_Most 2, Else_Fail {
  Loop inner Until passed, At_Most 3, Else_Fail {
    Loop deep 2 Times {
      Task_Agent fix "Fix the draft." {
        Read draft
        Produce note: string "A note."
        Continue
      }

      Next_Step check
    }

    Task_Agent check "Check the draft." {
      Read draft
      Produce passed: true_or_false "Whether the draft passes."
      Continue
    }

    Next_Step review
  }

  Task_Agent review "Review." {
    Read draft
    Produce done: true_or_false "Done."
    Continue
  }

  Next_Step end
}

End "The draft." {
  Read draft
}
"""
RULE = "Rule: a nested loop knows the loop that holds it, as a body step knows its loop. "


@pytest.fixture(scope="module")
def loops() -> dict[str, Any]:
    parser = importlib.import_module("aipr.language.parser")
    try:
        procedure = parser.parse_procedure(NESTED)
    except Exception as error:
        pytest.fail(f"{RULE}Parsing a loop inside a loop raised {error!r}.")
    return {loop.name: loop for loop in procedure.loops}


@pytest.mark.parametrize(("nested", "holder"), [("inner", "outer"), ("deep", "inner")])
def test_a_nested_loop_stores_the_loop_that_holds_it(
    loops: dict[str, Any], nested: str, holder: str
) -> None:
    stored = [
        getattr(loops[nested], field.name)
        for field in dataclasses.fields(loops[nested])
        if field.name != "exit"
    ]
    assert holder in stored, (
        f"{RULE}Store {holder!r} in a field of the Loop node {nested!r}, set by the parser; "
        "do not work it out from line numbers."
    )
