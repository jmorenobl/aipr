from aipr.parser import parse_procedure
from aipr.validator import validate_collect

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


def test_collect_ignores_the_continue_of_a_nested_loop_step() -> None:
    validate_collect(parse_procedure(_SOURCE))
