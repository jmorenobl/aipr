"""Unit tests of the label check of an aggregation over the item of a collected list."""

import pytest

from aipr.errors import ProcedureError
from aipr.language.parser import parse_procedure
from aipr.validation.labels import validate_comparison_labels

SOURCE = """Procedure policies "Check each policy."

Start "Input." {
  policies: list "The policies."
  Next_Step review
}

For review Over policies As policy, At_Most 5, Collect verdict Into verdicts {
  Decide check "Does it follow?" {
    Read policy
    Answer_Questions {
      follows: true_or_false "Does it follow {policy}?"
      fit: choice [good, poor] "How well does it fit {policy}?"
    }
    Produce verdict
    Continue
  }

  Next_Step again
}

For again Over verdicts As one, At_Most 5, Collect summary Into summaries {
  Aggregate summarize "What one verdict says." {
    Read one
    Aggregations {
      found: Any AGGREGATION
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


def _validate(aggregation: str) -> None:
    validate_comparison_labels(parse_procedure(SOURCE.replace("AGGREGATION", aggregation)))


def test_a_label_the_item_question_lacks_is_unknown_label() -> None:
    with pytest.raises(
        ProcedureError,
        match=r"unknown_label: maybe is not a label of one\.fit \(good, poor\)",
    ):
        _validate("one.fit == maybe")


def test_a_boolean_item_question_compared_with_a_word_is_unknown_label() -> None:
    with pytest.raises(ProcedureError, match=r"unknown_label: one\.follows is true_or_false"):
        _validate("one.follows == maybe")


def test_a_label_the_item_question_has_is_accepted() -> None:
    _validate("one.fit == good")
