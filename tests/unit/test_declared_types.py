"""Every declaration of a name agrees on its type."""

import pytest

from aipr.errors import ProcedureError
from aipr.model import Aggregation, Field, Procedure, Question, Step
from aipr.validation.declarations import declaration_problems, disputed_names
from aipr.validation.reads import validate_declared_types
from aipr.validation.routes import validate_route_branches


def _agent(name: str, *fields: Field) -> Step:
    return Step(name, "agent", produces=fields)


def _decide(name: str, line: int, *questions: Question) -> Step:
    key = Field("verdict", "decision", line=line)
    return Step(name, "decide", produces=(key,), questions=questions)


def _sum(name: str, line: int) -> Step:
    return Step(
        name,
        "aggregate",
        produces=(Field("verdict", "aggregate", line=line),),
        aggregations=(Aggregation("polite", "all", "other", line=line - 1),),
    )


def _pair(
    first: str,
    second: str,
    first_labels: tuple[str, ...] = (),
    second_labels: tuple[str, ...] = (),
) -> Procedure:
    return Procedure(
        "p",
        (
            _agent("soothe", Field("answer", first, labels=first_labels, line=3)),
            _agent("reply", Field("answer", second, labels=second_labels, line=9)),
        ),
    )


@pytest.mark.parametrize(
    "procedure",
    [
        pytest.param(_pair("string", "string"), id="one type"),
        pytest.param(_pair("float", "number"), id="float and number"),
        pytest.param(_pair("list", "array"), id="list and array"),
        pytest.param(
            _pair("choice", "choice", ("good", "bad"), ("bad", "good")),
            id="the labels of a choice in another order",
        ),
        pytest.param(
            _pair("score", "score", ("low", "high"), ("low", "high")),
            id="the levels of a score in one order",
        ),
        pytest.param(
            Procedure(
                "p",
                (
                    _decide("judge", 3, Question("polite", "true_or_false", line=2)),
                    _decide("check", 9, Question("polite", "true_or_false", line=8)),
                ),
            ),
            id="one question asked twice",
        ),
    ],
)
def test_declarations_that_agree_raise_nothing(procedure: Procedure) -> None:
    assert list(declaration_problems(procedure)) == []


@pytest.mark.parametrize(
    ("procedure", "line", "problem"),
    [
        pytest.param(
            _pair("string", "integer"),
            9,
            "answer is produced as an integer in reply and as a string in soothe",
            id="two types",
        ),
        pytest.param(
            _pair("number", "array"),
            9,
            "answer is produced as an array in reply and as a number in soothe",
            id="the words as written",
        ),
        pytest.param(
            _pair("choice", "choice", ("good", "bad"), ("good", "ugly")),
            9,
            "answer is produced as a choice [good, ugly] in reply "
            "and as a choice [good, bad] in soothe",
            id="other labels",
        ),
        pytest.param(
            _pair("score", "score", ("low", "high"), ("high", "low")),
            9,
            "answer is produced as a score [high, low] in reply "
            "and as a score [low, high] in soothe",
            id="the levels in another order",
        ),
        pytest.param(
            Procedure(
                "p",
                (
                    _decide("check", 9),
                    _agent("guess", Field("verdict", "string", line=3)),
                ),
            ),
            9,
            "verdict is produced as a decision in check and as a string in guess",
            id="the later line, not the later step",
        ),
        pytest.param(
            Procedure(
                "p",
                (
                    _decide("judge", 3, Question("tone", "true_or_false", line=2)),
                    _decide("check", 9, Question("tone", "choice", ("a", "b"), line=8)),
                ),
            ),
            8,
            "verdict.tone is produced as a choice [a, b] in check and as a true_or_false in judge",
            id="a question",
        ),
        pytest.param(
            Procedure("p", (_decide("judge", 3), _sum("total", 9))),
            9,
            "verdict is produced as an aggregation in total and as a decision in judge",
            id="the key of an Aggregate",
        ),
        pytest.param(
            Procedure(
                "p",
                (
                    _decide("judge", 3, Question("polite", "choice", ("a", "b"), line=2)),
                    _sum("total", 9),
                ),
            ),
            8,
            "verdict.polite is produced as a true_or_false in total "
            "and as a choice [a, b] in judge",
            id="an aggregation",
        ),
    ],
)
def test_the_first_declaration_that_disagrees_is_reported(
    procedure: Procedure, line: int, problem: str
) -> None:
    with pytest.raises(ProcedureError) as raised:
        validate_declared_types(procedure)

    assert str(raised.value) == f"procedure.aip:{line}: error type_mismatch: {problem}"


def test_only_the_names_that_disagree_are_disputed() -> None:
    procedure = Procedure(
        "p",
        (
            _agent("soothe", Field("answer", "string"), Field("note", "string")),
            _agent("reply", Field("answer", "integer"), Field("note", "string")),
        ),
    )

    assert disputed_names(procedure) == {"answer"}


def test_a_route_on_a_disputed_answer_is_not_judged() -> None:
    branches = (("good", "end"),)
    route = Step("by_mood", "route", reads=("answer",), branches=branches, branch_lines=(12,))
    pair = _pair("choice", "choice", ("good", "bad"), ("good", "ugly"))

    validate_route_branches(Procedure("p", (*pair.steps, route)))
