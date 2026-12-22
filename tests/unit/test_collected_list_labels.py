"""A list a For collects from a choice or a true_or_false key compares like that key."""

import pytest

from aipr.errors import ProcedureError
from aipr.language.parser import parse_procedure
from aipr.validation.labels import validate_comparison_labels

SOURCE = """Procedure claims "Rate each claim."

Start "Input." {
  claims: list "The claims."
  Next_Step each
}

For each Over claims As claim, At_Most 3, Collect rating Into ratings {
  Task_Agent rate "Rate {claim}" {
    Read claim
    Produce rating: KIND "The rating."
    Continue
  }

  Next_Step summarize
}

Aggregate summarize "Summary." {
  Read ratings
  Aggregations {
    any_weak: Any ratings == VALUE
  }
  Produce summary
  Next_Step end
}

End "The summary." {
  Read summary
}
"""


def _validate(kind: str, value: str) -> None:
    validate_comparison_labels(
        parse_procedure(SOURCE.replace("KIND", kind).replace("VALUE", value))
    )


def test_a_label_the_collected_choice_lacks_is_unknown_label() -> None:
    with pytest.raises(
        ProcedureError, match=r"unknown_label: maybe is not a label of ratings \(strong, weak\)"
    ):
        _validate("choice [strong, weak]", "maybe")


def test_a_label_the_collected_choice_has_is_valid() -> None:
    _validate("choice [strong, weak]", "weak")


def test_a_collected_boolean_compared_with_a_word_is_unknown_label() -> None:
    with pytest.raises(ProcedureError, match=r"unknown_label: ratings is true_or_false"):
        _validate("true_or_false", "maybe")
