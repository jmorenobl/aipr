from dataclasses import replace

import pytest

from aipr.errors import ProcedureError
from aipr.model import Aggregation, Field, Loop, Procedure, Question, Step
from aipr.validation.reads import validate_reads, validate_reads_available


def _for(name: str, body: str, exit_to: str = "") -> Loop:
    return Loop(name, "", 3, False, (body,), exit_to, 1, 1, "for")


def _procedure(
    collected: Step, read: str = "", prompt: str = "", items: str = "gathered"
) -> Procedure:
    start = Step("s", "start", produces=(Field("tickets", "list"),), next_step="each")
    note = Step(
        "note",
        "agent",
        instruction=prompt,
        reads=(read,) if read else (),
        reads_line=7,
        line=7,
        loop="again",
        continues=True,
    )
    loops = (
        replace(
            _for("each", "judge", exit_to="again"),
            items="tickets",
            item="ticket",
            collect="verdict",
            into="gathered",
        ),
        replace(_for("again", "note"), items=items, item="one"),
    )
    return Procedure("p", (start, collected, note), loops)


def _collected(kind: str = "agent", field_type: str = "string") -> Step:
    return Step(
        "judge",
        kind,
        produces=(Field("verdict", field_type),),
        questions=(Question("ready", "true_or_false", "Ready?"),) if kind == "decide" else (),
        aggregations=(Aggregation("all", "all", "ticket"),) if kind == "aggregate" else (),
        loop="each",
        continues=True,
    )


DECISION = _collected("decide", "decision")


@pytest.mark.parametrize(
    ("collected", "read"),
    [
        pytest.param(DECISION, "one", id="the item whole"),
        pytest.param(DECISION, "one.ready", id="a question"),
        pytest.param(DECISION, "one.ready.value", id="the value of a question"),
        pytest.param(_collected("aggregate", "aggregation"), "one.all", id="an aggregation"),
        pytest.param(_collected(field_type="true_or_false"), "one.value", id="an answer's value"),
    ],
)
def test_the_item_may_be_read_for_what_the_collected_key_has(collected: Step, read: str) -> None:
    procedure = _procedure(collected, read)
    validate_reads(procedure)
    validate_reads_available(procedure)


def test_a_prompt_may_name_a_question_of_the_item() -> None:
    procedure = _procedure(DECISION, prompt="Why: {one.ready}")
    validate_reads(procedure)
    validate_reads_available(procedure)


@pytest.mark.parametrize(
    ("collected", "read", "complaint"),
    [
        pytest.param(
            DECISION,
            "one.closed",
            "unknown_field: one has no question closed",
            id="a question",
        ),
        pytest.param(
            DECISION,
            "one.ready.other",
            "unknown_field: one.ready is a true_or_false answer; its fields are value and "
            "confidence",
            id="a field of a question",
        ),
        pytest.param(
            _collected("aggregate", "aggregation"),
            "one.some",
            "unknown_field: one has no aggregation some",
            id="an aggregation",
        ),
        pytest.param(
            _collected(field_type="true_or_false"),
            "one.other",
            "unknown_field: one is a true_or_false answer; its fields are value and confidence",
            id="a field of an answer",
        ),
        pytest.param(
            _collected(),
            "one.ready",
            "unknown_field: one is a string and has no field ready",
            id="a field of a plain value",
        ),
        pytest.param(
            _collected(),
            "one.subject.text",
            "unknown_field: one is a string and has no field subject.text",
            id="a deep field of a plain value",
        ),
    ],
)
def test_a_wrong_read_of_the_item_names_it_as_written(
    collected: Step, read: str, complaint: str
) -> None:
    with pytest.raises(ProcedureError) as raised:
        validate_reads(_procedure(collected, read))
    assert str(raised.value) == f"procedure.aip:7: error {complaint}"


def test_a_field_of_an_untyped_item_is_not_judged_by_a_later_key_of_its_name() -> None:
    procedure = _procedure(DECISION, "one.value", items="tickets")
    later = Step("later", "agent", produces=(Field("one", "string"),))
    validate_reads(replace(procedure, steps=(*procedure.steps, later)))


def test_the_item_of_a_list_nothing_collected_has_no_question() -> None:
    with pytest.raises(ProcedureError) as raised:
        validate_reads(_procedure(DECISION, "one.ready", items="tickets"))
    assert str(raised.value) == (
        "procedure.aip:7: error unknown_key: one.ready is read in note before any step produces it"
    )
