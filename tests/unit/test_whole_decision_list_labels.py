"""A whole list of decisions compared with a label checks each of its questions."""

import pytest

from aipr.errors import ProcedureError
from aipr.language.parser import parse_procedure
from aipr.validation.labels import validate_comparison_labels

SOURCE = """Procedure policies "Check the work against each policy."

Start "Input." {
  work: string "The work."
  policies: list "The policies."
  Next_Step review
}

For review Over policies As policy, At_Most 5, Collect verdict Into verdicts {
  Decide check "Does the work follow this policy?" {
    Read work
    Answer_Questions {
      follows: true_or_false "Does the work follow {policy}?"
      fit: choice [good, poor] "How well does it fit {policy}?"
    }
    Produce verdict
    Continue
  }

  Next_Step summarize
}

Aggregate summarize "Summary." {
  Read verdicts
  Aggregations {
    any_hold: Any verdicts == VALUE
  }
  Produce summary
  Next_Step end
}

End "The summary." {
  Read summary
}
"""


def _validate(value: str) -> None:
    validate_comparison_labels(parse_procedure(SOURCE.replace("VALUE", value)))


def test_a_label_the_boolean_question_lacks_is_unknown_label() -> None:
    with pytest.raises(
        ProcedureError,
        match=r"unknown_label: verdicts\.follows is true_or_false and compares with true or false",
    ):
        _validate("good")


def test_a_label_no_question_accepts_is_still_refused() -> None:
    with pytest.raises(ProcedureError, match=r"unknown_label: verdicts\.follows"):
        _validate("maybe")
