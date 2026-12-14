import pytest

from aipr.errors import ProcedureError
from aipr.parser import parse_procedure
from aipr.validator import validate_duplicate_producers

SOURCE = """Procedure polish "Nested."

Start "Input." {
  topic: string "The topic."
  Next_Step outer
}

Loop outer 2 Times {
  Loop inner 2 Times {
    Task_Agent write "Write a draft." {
      Read topic
      Produce draft: string "The draft."
      Continue
    }

    Next_Step rewrite
  }

  Task_Agent rewrite "Rewrite the draft." {
    Read draft
    Produce draft: string "The new draft."
    Continue
  }

  Next_Step end
}

End "The topic." {
  Read topic
}
"""


def test_step_after_inner_loop_producing_the_inner_key_is_duplicate_producer() -> None:
    with pytest.raises(ProcedureError, match=r":21: error duplicate_producer"):
        validate_duplicate_producers(parse_procedure(SOURCE))
