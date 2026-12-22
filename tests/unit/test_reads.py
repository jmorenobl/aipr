"""Unit tests of the check of what a step reads, run before the step."""

from dataclasses import replace

import pytest

from aipr.errors import StepFailedError
from aipr.execution.reads import refuse_reads
from aipr.model import Field, JsonObject, Step

STEP = Step("send", "agent", reads=("summary", "urgent"))


def _refusal(step: Step, state: JsonObject, seen: tuple[str, ...] | None = None) -> str:
    visible = step if seen is None else replace(step, reads=seen)
    with pytest.raises(StepFailedError) as refused:
        refuse_reads(step, visible, state)
    return refused.value.reason


def test_the_first_of_two_missing_reads_is_named() -> None:
    assert _refusal(STEP, {}) == "summary is not in the state"


def test_the_second_read_is_named_when_only_it_is_missing() -> None:
    assert _refusal(STEP, {"summary": "s"}) == "urgent is not in the state"


def test_a_refused_read_fails_as_invalid_input_that_never_ran() -> None:
    with pytest.raises(StepFailedError) as refused:
        refuse_reads(STEP, STEP, {})
    failure = refused.value
    assert (failure.step, failure.code, failure.attempts, failure.details) == (
        "send",
        "invalid_input",
        0,
        {},
    )


def test_a_missing_dotted_path_is_named_as_written() -> None:
    step = Step("weigh", "script", reads=("tone.confidence",))
    assert _refusal(step, {"tone": {"value": "a"}}) == "tone.confidence is not in the state"


def test_a_step_whose_reads_are_all_there_is_let_run() -> None:
    refuse_reads(STEP, STEP, {"summary": "s", "urgent": None})


def test_the_second_typed_read_is_checked() -> None:
    typed = (Field("summary", "string"), Field("urgent", "boolean"))
    step = replace(STEP, typed_reads=typed)
    state: JsonObject = {"summary": "s", "urgent": 1}
    assert _refusal(step, state) == "urgent: 1 is not of type boolean"


def test_a_missing_read_is_named_before_a_mistyped_one() -> None:
    step = replace(STEP, typed_reads=(Field("summary", "string"),))
    assert _refusal(step, {"summary": 7}) == "urgent is not in the state"


def test_an_item_of_another_type_is_refused() -> None:
    step = Step("draft", "agent", reads=("ticket",), typed_reads=(Field("ticket", "string"),))
    assert _refusal(step, {"ticket": 7}) == "ticket: 7 is not of type string"


def test_an_answer_is_judged_by_its_value() -> None:
    step = Step("s", "agent", reads=("ok",), typed_reads=(Field("ok", "true_or_false"),))
    refuse_reads(step, step, {"ok": {"value": True, "confidence": 0.9}})


def test_a_choice_read_without_labels_takes_any_label() -> None:
    step = Step("s", "agent", reads=("tone",), typed_reads=(Field("tone", "choice"),))
    refuse_reads(step, step, {"tone": {"value": "whatever"}})


def test_dotted_typed_reads_sharing_a_last_word_are_judged_apart() -> None:
    typed = (Field("a.value", "boolean"), Field("b.value", "string"))
    step = Step("s", "agent", reads=("a.value", "b.value"), typed_reads=typed)
    state: JsonObject = {"a": {"value": True}, "b": {"value": "x"}, "value": "x"}
    refuse_reads(step, replace(step, reads=("value", "value")), state)


@pytest.mark.parametrize("kind", ["start", "end"])
def test_start_and_end_are_exempt(kind: str) -> None:
    step = Step("s", kind, reads=("absent",))
    refuse_reads(step, step, {})
