"""Parsing and validation of a Decide step."""

import pytest

from aipr.errors import ProcedureError
from aipr.language.parser import parse_procedure
from aipr.validation.reads import validate_reads, validate_reads_available
from aipr.validation.routes import validate_route_branches, validate_route_reads

PROCEDURE = """Procedure support "Classify."

tone_question = "How does the customer sound?"

Start "Input." {
  message: string "The message."
  Next_Step classify
}

Decide classify "Classify." {
  Read message
  Answer_Questions {
    billing: true_or_false "Is it about a charge?"
      true:  "It names a charge."
      false: "Something else."
    tone: choice [angry, calm] tone_question
      angry: "Frustrated."
      calm:  "Neutral."
  }
  Produce classification
  Next_Step by_tone
}

Route by_tone "Branch." {
  Read classification.tone
  Confidence_Below 0.8 -> end
  angry -> end
  calm  -> end
}

End "Done." {
  Read classification
}
"""


def test_decide_history_is_false_when_not_written() -> None:
    assert parse_procedure(PROCEDURE).step("classify").history is False


def test_decide_history_true_is_read() -> None:
    text = PROCEDURE.replace("  Produce classification", "  History true\n  Produce classification")
    assert parse_procedure(text).step("classify").history is True


def test_decide_history_false_is_read() -> None:
    text = PROCEDURE.replace(
        "  Produce classification", "  History false\n  Produce classification"
    )
    assert parse_procedure(text).step("classify").history is False


@pytest.mark.parametrize(("written", "named"), [("maybe", "'maybe'"), ("TRUE", "'TRUE'")])
def test_decide_history_rejects_other_values(written: str, named: str) -> None:
    text = PROCEDURE.replace("  Produce classification", f"  History {written}\n  Produce x")
    with pytest.raises(
        ProcedureError, match=f"expected true or false after 'History', got {named}"
    ):
        parse_procedure(text)


def test_decide_is_a_step_of_kind_decide() -> None:
    step = parse_procedure(PROCEDURE).step("classify")
    assert step.kind == "decide"


def test_decide_produce_names_an_untyped_key() -> None:
    step = parse_procedure(PROCEDURE).step("classify")
    assert [(f.name, f.type) for f in step.produces] == [("classification", "decision")]


def test_question_keeps_type_and_criteria() -> None:
    billing = parse_procedure(PROCEDURE).step("classify").questions[0]
    assert (billing.type, billing.criteria) == (
        "true_or_false",
        (("true", "It names a charge."), ("false", "Something else.")),
    )


def test_question_resolves_a_named_instruction() -> None:
    tone = parse_procedure(PROCEDURE).step("classify").questions[1]
    assert tone.instruction == "How does the customer sound?"


def test_choice_answer_labels_are_its_labels() -> None:
    tone = parse_procedure(PROCEDURE).step("classify").questions[1]
    assert tone.answer_labels == ("angry", "calm")


def test_true_or_false_answer_labels_are_true_and_false() -> None:
    billing = parse_procedure(PROCEDURE).step("classify").questions[0]
    assert billing.answer_labels == ("true", "false")


def test_a_valid_decide_passes_the_read_and_branch_checks() -> None:
    procedure = parse_procedure(PROCEDURE)
    validate_reads(procedure)
    validate_reads_available(procedure)
    validate_route_branches(procedure)
    validate_route_reads(procedure)


def test_a_route_without_a_branch_for_a_label_is_refused() -> None:
    procedure = parse_procedure(PROCEDURE.replace("  calm  -> end\n", ""))
    with pytest.raises(ProcedureError, match="missing_branch"):
        validate_route_branches(procedure)


def test_a_branch_for_a_label_the_decision_answer_lacks_is_refused() -> None:
    procedure = parse_procedure(
        PROCEDURE.replace("  calm  -> end\n", "  calm  -> end\n  odd -> end\n")
    )
    with pytest.raises(ProcedureError, match="unknown_label: odd"):
        validate_route_branches(procedure)


def test_a_word_that_is_not_a_question_is_a_syntax_error() -> None:
    text = PROCEDURE.replace("    tone: choice [angry, calm] tone_question", "    nonsense")
    with pytest.raises(ProcedureError, match="syntax_error: expected a question or '}'"):
        parse_procedure(text)


def test_a_score_question_parses_with_its_levels() -> None:
    text = PROCEDURE.replace(
        "    tone: choice [angry, calm] tone_question",
        '    tone: score [low, high] "How much?"',
    )
    decide = next(step for step in parse_procedure(text).steps if step.kind == "decide")
    question = next(ask for ask in decide.questions if ask.name == "tone")
    assert (question.type, question.labels) == ("score", ("low", "high"))


def test_a_criterion_before_any_question_is_a_syntax_error() -> None:
    text = PROCEDURE.replace(
        '    billing: true_or_false "Is it about a charge?"\n',
        '    true: "orphan"\n    billing: true_or_false "Is it about a charge?"\n',
    )
    with pytest.raises(
        ProcedureError, match="syntax_error: expected a question or '}', got 'true'"
    ):
        parse_procedure(text)
