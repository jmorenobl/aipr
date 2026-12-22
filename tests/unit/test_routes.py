"""Unit tests of the Route rules: the answers, their branches and what is no answer."""

import pytest

from aipr.errors import ProcedureError
from aipr.model import Aggregation, Field, Loop, Procedure, Question, Step
from aipr.validation.aggregations import validate_confidence_checks
from aipr.validation.routes import answer_values, validate_route_branches, validate_route_reads

_TONE = Field("tone", "choice", labels=("calm", "angry"))


def _producing(kind: str, field: Field) -> Procedure:
    return Procedure("p", (Step("s", kind, produces=(field,)),))


@pytest.mark.parametrize("kind", ["agent", "script", "start"])
@pytest.mark.parametrize(
    ("field", "values"),
    [
        (_TONE, ("calm", "angry")),
        (Field("tone", "score", labels=("low", "high")), ("low", "high")),
        (Field("tone", "true_or_false"), ("true", "false")),
    ],
    ids=["choice", "score", "true_or_false"],
)
def test_a_declared_answer_has_its_values(kind: str, field: Field, values: tuple[str, ...]) -> None:
    assert answer_values(_producing(kind, field)) == {"tone": values}


@pytest.mark.parametrize(
    "plain", ["string", "integer", "number", "float", "boolean", "list", "object"]
)
def test_a_plain_value_is_no_answer(plain: str) -> None:
    assert answer_values(_producing("agent", Field("k", plain))) == {}


def test_a_decision_answers_each_question() -> None:
    questions = (
        Question("tone", "choice", ("calm", "angry")),
        Question("level", "score", ("low", "high")),
        Question("billing", "true_or_false"),
    )
    decide = Step("d", "decide", produces=(Field("c", "decision"),), questions=questions)
    assert answer_values(Procedure("p", (decide,))) == {
        "c.tone": ("calm", "angry"),
        "c.level": ("low", "high"),
        "c.billing": ("true", "false"),
    }


def test_an_aggregation_answers_true_or_false() -> None:
    aggregate = Step(
        "a",
        "aggregate",
        produces=(Field("summary", "aggregate"),),
        aggregations=(Aggregation("all_ok", "all", "ok"),),
    )
    assert answer_values(Procedure("p", (aggregate,))) == {"summary.all_ok": ("true", "false")}


def _routing(*labels: str, read: str = "tone", confidence: float | None = None) -> Procedure:
    """A choice of three labels and a Route with one branch per line, from line 10."""
    field = Field("tone", "choice", labels=("angry", "calm", "sad"))
    route = Step(
        "by_tone",
        "route",
        reads=(read,),
        reads_line=8,
        branches=tuple((label, "end") for label in labels),
        branch_lines=tuple(range(10, 10 + len(labels))),
        confidence_below=confidence,
        confidence_target="end" if confidence else "",
        confidence_line=9 if confidence else 0,
    )
    return Procedure("p", (Step("s", "agent", produces=(field,)), route))


def test_one_branch_per_value_is_accepted() -> None:
    validate_route_branches(_routing("sad", "calm", "angry"))


@pytest.mark.parametrize(
    ("labels", "problem"),
    [
        (("angry", "odd", "calm", "sad"), "11: error unknown_label: odd is not a label of tone"),
        (("two", "angry", "one"), "10: error unknown_label: two, one are not labels of tone"),
        (("c", "a", "b"), "10: error unknown_label: c, a, b are not labels of tone"),
        (("Angry", "calm", "sad"), "10: error unknown_label: Angry is not a label of tone"),
    ],
    ids=["one", "two and missing", "three", "another case"],
)
def test_wrong_branches_are_one_unknown_label(labels: tuple[str, ...], problem: str) -> None:
    with pytest.raises(ProcedureError) as raised:
        validate_route_branches(_routing(*labels))
    assert str(raised.value) == f"procedure.aip:{problem} (angry, calm, sad)"


@pytest.mark.parametrize(
    ("labels", "confidence", "missing"),
    [
        (("calm",), None, "angry, sad"),
        ((), None, "angry, calm, sad"),
        (("angry", "calm"), 0.5, "sad"),
    ],
    ids=["in the answer's order", "no branch", "confidence is no branch"],
)
def test_values_without_a_branch_are_missing_branch(
    labels: tuple[str, ...], confidence: float | None, missing: str
) -> None:
    with pytest.raises(ProcedureError) as raised:
        validate_route_branches(_routing(*labels, confidence=confidence))
    assert str(raised.value) == (
        f"procedure.aip:8: error missing_branch: by_tone has no branch for {missing} of tone"
    )


def test_an_unknown_read_is_left_to_later_checks() -> None:
    validate_route_branches(_routing("odd", read="nothing"))


def test_a_loop_path_is_left_to_later_checks_even_if_a_step_produces_it() -> None:
    procedure = _producing("agent", Field("index", "true_or_false"))
    route = Step("go", "route", reads=("index",))
    validate_route_branches(Procedure("p", (*procedure.steps, route)))


_NOT_ANSWERS = Procedure(
    "p",
    (
        Step("start", "start", produces=(Field("urgent", "boolean"), Field("notes", "list"))),
        Step("classify", "agent", produces=(Field("name", "string"), _TONE), loop="each"),
        Step(
            "pick",
            "decide",
            produces=(Field("verdict", "decision"),),
            questions=(Question("tone", "choice", ("a", "b")),),
        ),
        Step(
            "sum",
            "aggregate",
            produces=(Field("summary", "aggregate"),),
            aggregations=(Aggregation("all_ok", "all", "ok"),),
        ),
    ),
    (Loop("each", "", 2, False, ("classify",), "end", 9, 1, "for", "notes", "note", into="tones"),),
)


@pytest.mark.parametrize(
    "key",
    [
        "urgent",
        "notes",
        "name",
        "verdict",
        "summary",
        "index",
        "each",
        "each.iterations",
        "note",
        "tones",
        "tone.value",
        "tone.confidence",
        "verdict.tone.value",
    ],
)
def test_a_route_on_something_else_than_an_answer_is_refused(key: str) -> None:
    route = Step("go", "route", reads=(key,), reads_line=18)
    procedure = Procedure("p", (*_NOT_ANSWERS.steps, route), _NOT_ANSWERS.loops)
    with pytest.raises(ProcedureError) as raised:
        validate_route_reads(procedure)
    assert str(raised.value) == (
        f"procedure.aip:18: error condition_on_plain_value: {key} "
        "is not an answer and a Route cannot branch on it"
    )


def _routing_an_item(
    *labels: str, read: str = "one", collect: str = "tone", confidence: float | None = None
) -> Procedure:
    """A Route, in a For over the list another For collected, with one branch per line."""
    route = Step(
        "by_one",
        "route",
        reads=(read,),
        reads_line=8,
        branches=tuple((label, "end") for label in labels),
        branch_lines=tuple(range(10, 10 + len(labels))),
        confidence_below=confidence,
        confidence_line=9 if confidence else 0,
        loop="again",
    )
    loops = (
        Loop(
            "each", "", 2, False, ("classify",), "again", 1, 1, "for", "all", "it", collect, "ones"
        ),
        Loop("again", "", 2, False, ("by_one",), "end", 2, 2, "for", "ones", "one"),
    )
    return Procedure("p", (*_NOT_ANSWERS.steps, route), loops)


@pytest.mark.parametrize(
    ("read", "collect", "labels"),
    [("one", "tone", ("calm", "angry")), ("one.tone", "verdict", ("a", "b"))],
    ids=["a collected answer", "a question of a collected decision"],
)
def test_a_route_on_a_collected_item_is_accepted(
    read: str, collect: str, labels: tuple[str, ...]
) -> None:
    procedure = _routing_an_item(*labels, read=read, collect=collect)
    validate_route_branches(procedure)
    validate_route_reads(procedure)


def test_a_route_on_a_collected_item_names_it_as_written() -> None:
    with pytest.raises(ProcedureError) as raised:
        validate_route_branches(_routing_an_item("calm"))
    assert str(raised.value) == (
        "procedure.aip:8: error missing_branch: by_one has no branch for angry of one"
    )


@pytest.mark.parametrize("collect", ["name", "nothing"])
def test_a_route_on_an_item_that_is_no_answer_is_refused(collect: str) -> None:
    with pytest.raises(ProcedureError) as raised:
        validate_route_reads(_routing_an_item("calm", collect=collect))
    assert str(raised.value) == (
        "procedure.aip:8: error condition_on_plain_value: one "
        "is not an answer and a Route cannot branch on it"
    )


def test_a_route_cannot_check_the_confidence_of_an_agent_answer_item() -> None:
    with pytest.raises(ProcedureError) as raised:
        validate_confidence_checks(_routing_an_item("calm", "angry", confidence=0.5))
    assert str(raised.value) == (
        "procedure.aip:9: error confidence_on_agent_answer: "
        "one is an agent's answer and has no confidence to check"
    )


@pytest.mark.parametrize("key", ["tone", "verdict.tone", "summary.all_ok"])
def test_a_route_on_an_answer_is_accepted(key: str) -> None:
    route = Step("go", "route", reads=(key,))
    validate_route_reads(Procedure("p", (*_NOT_ANSWERS.steps, route), _NOT_ANSWERS.loops))
