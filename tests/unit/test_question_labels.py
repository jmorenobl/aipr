import pytest

from aipr.errors import ProcedureError
from aipr.model import Procedure, Question, Step
from aipr.validator import validate_question_labels


def _procedure(question: Question) -> Procedure:
    return Procedure("p", (Step("s", "decide", questions=(question,)),))


def test_choice_with_one_label_is_refused() -> None:
    with pytest.raises(ProcedureError, match="3: error question_labels: tone"):
        validate_question_labels(_procedure(Question("tone", "choice", ("angry",), "", line=3)))


def test_true_or_false_with_labels_is_refused() -> None:
    with pytest.raises(ProcedureError, match="error question_labels: ok"):
        validate_question_labels(_procedure(Question("ok", "true_or_false", ("a",), "", line=3)))


def test_repeated_label_is_refused() -> None:
    with pytest.raises(ProcedureError, match="error question_labels: tone"):
        validate_question_labels(
            _procedure(Question("tone", "choice", ("a", "a", "b"), "", line=3))
        )


def test_question_asked_twice_is_refused_at_the_second() -> None:
    first = Question("tone", "choice", ("a", "b"), "", line=3)
    second = Question("tone", "true_or_false", (), "", line=4)
    procedure = Procedure("p", (Step("s", "decide", questions=(first, second)),))
    with pytest.raises(ProcedureError, match="4: error duplicate_question: tone"):
        validate_question_labels(procedure)


def test_choice_with_two_labels_is_accepted() -> None:
    validate_question_labels(_procedure(Question("tone", "choice", ("a", "b"), "", line=3)))
