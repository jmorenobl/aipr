"""The type a Read writes against the type of what it reads."""

import pytest

from aipr.errors import ProcedureError
from aipr.language.parser import parse_procedure
from aipr.model import Aggregation, Field, Loop, Procedure, Question, Step
from aipr.validation.declarations import type_of, with_article
from aipr.validation.reads import validate_typed_reads


def _for(name: str, items: str, item: str, collect: str, into: str) -> Loop:
    return Loop(name, "", 3, False, ("note",), "", 1, 1, "for", items, item, collect, into)


SPLIT = _for("split", "tickets", "ticket", "urgent", "flags")
AGAIN = _for("again", "flags", "flag", "", "")

PROCEDURE = Procedure(
    "p",
    (
        Step(
            "start",
            "start",
            produces=(
                Field("tickets", "array", line=1),
                Field("budget", "number", line=2),
                Field("mood", "choice", line=3),
                Field("rank", "score", line=4),
                Field("urgent", "true_or_false", line=5),
            ),
        ),
        Step(
            "judge",
            "decide",
            produces=(Field("verdict", "decision", line=6),),
            questions=(Question("polite", "true_or_false", line=7),),
        ),
        Step(
            "sum",
            "aggregate",
            produces=(Field("checks", "aggregate", line=8),),
            aggregations=(Aggregation("calm", "all", "verdict", line=9),),
        ),
    ),
    (SPLIT, AGAIN),
)


@pytest.mark.parametrize(
    ("loop", "path", "expected"),
    [
        pytest.param(None, "tickets", "list", id="the alias of list"),
        pytest.param(None, "budget", "float", id="the alias of float"),
        pytest.param(None, "flags", "list", id="an Into list"),
        pytest.param(None, "verdict", "decision", id="a decision"),
        pytest.param(None, "verdict.polite", "true_or_false", id="a question"),
        pytest.param(None, "checks", "aggregation", id="an aggregation key"),
        pytest.param(None, "checks.calm", "true_or_false", id="an aggregation"),
        pytest.param(None, "urgent.value", "boolean", id="the value of a true_or_false"),
        pytest.param(None, "mood.value", "string", id="the value of a choice"),
        pytest.param(None, "rank.value", "string", id="the value of a score"),
        pytest.param(None, "mood.confidence", "float", id="a confidence"),
        pytest.param(None, "split.index", "integer", id="the index of a loop"),
        pytest.param(None, "split.iterations", "integer", id="the passes of a loop"),
        pytest.param(None, "index", "integer", id="bare index"),
        pytest.param(None, "iterations", "integer", id="bare iterations"),
        pytest.param(None, "split", None, id="a whole loop key"),
        pytest.param(None, "budget.value", None, id="a field of a plain value"),
        pytest.param(None, "nothing", None, id="an unknown name"),
        pytest.param(AGAIN, "flag", "true_or_false", id="a collected item"),
        pytest.param(AGAIN, "flag.value", "boolean", id="the value of an item"),
        pytest.param(SPLIT, "ticket", None, id="an item of a list nothing collected"),
    ],
)
def test_type_of_a_path(loop: Loop | None, path: str, expected: str | None) -> None:
    assert type_of(PROCEDURE, loop, path) == expected


@pytest.mark.parametrize(
    ("kind", "expected"),
    [
        ("integer", "an integer"),
        ("object", "an object"),
        ("array", "an array"),
        ("aggregation", "an aggregation"),
        ("string", "a string"),
    ],
)
def test_a_type_takes_its_article(kind: str, expected: str) -> None:
    assert with_article(kind) == expected


def _greet(read: str) -> Procedure:
    return parse_procedure(
        "\n".join(
            [
                'Procedure greet "Greet."',
                'Start "In." {',
                'name: string "Who." budget: float "Hours."',
                "Next_Step end",
                "}",
                'End "Done." {',
                read,
                "}",
            ]
        )
    )


@pytest.mark.parametrize(
    "read",
    ["Read name", "Read name: string", "Read budget: number"],
    ids=["untyped", "same_type", "alias"],
)
def test_a_read_of_the_right_type_is_accepted(read: str) -> None:
    validate_typed_reads(_greet(read))


def test_a_read_of_another_type_is_type_mismatch_on_its_line() -> None:
    with pytest.raises(ProcedureError) as raised:
        validate_typed_reads(_greet("Read name: integer"))

    problem = "name is read as an integer in end, but it is a string"
    assert str(raised.value) == f"procedure.aip:7: error type_mismatch: {problem}"
