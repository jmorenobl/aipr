"""Unit tests of a probability bar on the item of a list an Aggregate reads."""

import pytest

from aipr.errors import ProcedureError
from aipr.language.parser import parse_procedure
from aipr.validation.aggregations import validate_aggregation_bars

SOURCE = """Procedure claims "Rate each claim of a draft, then sum up each rating."

Start "Input." {
  claims: list "The claims in the draft."
  Next_Step each
}

For each Over claims As claim, At_Most 3, Collect rating Into ratings {
  PRODUCER

  Next_Step again
}

For again Over ratings As one, At_Most 3, Collect summary Into summaries {
  Aggregate summarize "Whether this one claim is weak." {
    Read one
    Aggregations {
      weak: Any one == weak With Probability_Above 0.5
    }
    Produce summary
    Continue
  }

  Next_Step end
}

End "The summaries." {
  Read summaries
}
"""

AGENT = """Task_Agent rate "How well supported is this claim? {claim}" {
    Read claim
    Produce rating: choice [strong, weak] "How well supported the claim is."
    Continue
  }"""

SCRIPT = """Execute rate "Rate the claim." {
    Read claim
    Run_Script scripts/rate.py
    Produce rating: choice [strong, weak] "How well supported the claim is."
    Continue
  }"""


def test_bar_on_the_item_of_a_list_collected_from_an_agent_answer_is_refused() -> None:
    procedure = parse_procedure(SOURCE.replace("PRODUCER", AGENT))
    with pytest.raises(
        ProcedureError,
        match=r"procedure\.aip:22: error confidence_on_agent_answer: "
        r"one is an agent's answer and has no probability to bar",
    ):
        validate_aggregation_bars(procedure)


def test_bar_on_the_item_of_a_list_collected_from_a_script_answer_is_accepted() -> None:
    validate_aggregation_bars(parse_procedure(SOURCE.replace("PRODUCER", SCRIPT)))
