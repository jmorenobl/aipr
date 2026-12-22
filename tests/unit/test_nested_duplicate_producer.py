import pytest

from aipr.errors import ProcedureError
from aipr.language.parser import parse_procedure
from aipr.validation.producers import validate_duplicate_producers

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

AFTER_FOR = """Procedure batch "Reply to every ticket, then to the queue."

Start "Input." {
  tickets: list "The tickets."
  Next_Step each
}

For each Over tickets As ticket, At_Most 5, Collect reply Into replies {
  Task_Agent draft "Reply to this ticket." {
    Read ticket
    Produce reply: string "The reply."
    Continue
  }

  Next_Step overall
}

Task_Agent overall "Write one reply." {
  Read replies
  Produce reply: string "The reply to the queue."
  Next_Step end
}

End "The reply." {
  Read reply
}
"""

AFTER_LOOP_IN_FOR = """Procedure batch "Reply to every ticket twice, then to the queue."

Start "Input." {
  tickets: list "The tickets."
  Next_Step each
}

For each Over tickets As ticket, At_Most 5 {
  Loop twice 2 Times {
    Task_Agent draft "Reply to this ticket." {
      Read ticket
      Produce reply: string "The reply."
      Continue
    }

    Continue
  }

  Next_Step overall
}

Task_Agent overall "Write one reply." {
  Read tickets
  Produce reply: string "The reply to the queue."
  Next_Step end
}

End "The reply." {
  Read reply
}
"""


def test_step_after_inner_loop_producing_the_inner_key_is_duplicate_producer() -> None:
    with pytest.raises(ProcedureError, match=r":21: error duplicate_producer"):
        validate_duplicate_producers(parse_procedure(SOURCE))


@pytest.mark.parametrize(
    "source", [AFTER_FOR, AFTER_LOOP_IN_FOR], ids=["for", "loop-inside-the-for"]
)
def test_step_after_a_for_may_produce_a_key_only_its_passes_wrote(source: str) -> None:
    validate_duplicate_producers(parse_procedure(source))
