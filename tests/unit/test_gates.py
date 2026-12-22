"""Unit tests of the gates, with an in-memory fake of the script port."""

from collections.abc import Sequence

import pytest

from aipr.errors import AgentUnavailableError
from aipr.execution.gates import (
    checks_gate,
    judge_gate,
    mistyped,
    out_of_range,
    run_gates,
    type_gate,
    unexpected_field,
    value_only_gate,
)
from aipr.model import Field, JsonObject, JsonValue
from aipr.ports import ScriptResult


class FakeScripts:
    def __init__(self, result: ScriptResult) -> None:
        self.result = result
        self.calls: list[tuple[str, JsonObject]] = []

    def run(self, script: str, payload: JsonObject, _arguments: Sequence[str] = ()) -> ScriptResult:
        self.calls.append((script, payload))
        return self.result


TONE = Field("tone", "choice", labels=("angry", "calm"))


def test_unexpected_field_rejects_a_field_the_type_lacks() -> None:
    answer: JsonObject = {"tone": {"value": "calm", "noul": 0.9}}
    assert unexpected_field([TONE], answer) == "tone: unexpected field 'noul'"


def test_unexpected_field_accepts_a_field_the_type_has() -> None:
    answer: JsonObject = {"tone": {"value": "calm", "confidence": 0.9}}
    assert unexpected_field([TONE], answer) is None


def test_unexpected_field_ignores_plain_values() -> None:
    assert unexpected_field([TONE], {"tone": "calm"}) is None


def test_out_of_range_rejects_a_confidence_above_one() -> None:
    answer: JsonObject = {"tone": {"value": "calm", "confidence": 1.4}}
    assert out_of_range([TONE], answer) == "tone: the confidence 1.4 is not a number from 0 to 1"


def test_out_of_range_rejects_a_negative_noul() -> None:
    flag = Field("ok", "true_or_false")
    answer: JsonObject = {"ok": {"value": True, "noul": -0.1}}
    assert out_of_range([flag], answer) == "ok: the noul -0.1 is not a number from 0 to 1"


def test_out_of_range_rejects_probabilities_outside_the_range() -> None:
    answer: JsonObject = {"tone": {"value": "calm", "probabilities": {"calm": 1.5}}}
    assert out_of_range([TONE], answer) == "tone: the probabilities are not numbers from 0 to 1"


def test_out_of_range_rejects_a_confidence_that_is_not_a_number() -> None:
    answer: JsonObject = {"tone": {"value": "calm", "confidence": "high"}}
    assert out_of_range([TONE], answer) == "tone: the confidence 'high' is not a number from 0 to 1"


def test_out_of_range_accepts_values_inside_the_range() -> None:
    answer: JsonObject = {
        "tone": {"value": "calm", "confidence": 1, "probabilities": {"calm": 0.7, "angry": 0.3}}
    }
    assert out_of_range([TONE], answer) is None


def test_out_of_range_accepts_an_answer_object_with_only_its_value() -> None:
    assert out_of_range([TONE], {"tone": {"value": "calm"}}) is None


def test_out_of_range_ignores_a_plain_value() -> None:
    assert out_of_range([TONE], {"tone": "calm"}) is None


@pytest.mark.parametrize("field", ["confidence", "noul", "probabilities"])
def test_out_of_range_takes_a_null_field_as_absent(field: str) -> None:
    assert out_of_range([TONE], {"tone": {"value": "calm", field: None}}) is None


def test_type_gate_accepts_an_answer_object_by_its_value() -> None:
    assert type_gate([TONE])({}, {"tone": {"value": "calm"}}) is None


def test_type_gate_rejects_an_answer_object_with_a_wrong_label() -> None:
    reason = type_gate([TONE])({}, {"tone": {"value": "furious"}})
    assert reason == "tone: 'furious' is not one of the labels ['angry', 'calm']"


def test_value_only_gate_rejects_extra_fields() -> None:
    answer: JsonObject = {"tone": {"value": "calm", "confidence": 0.9}}
    assert value_only_gate([TONE])({}, answer) == "tone: unexpected field 'confidence'"


def test_value_only_gate_accepts_plain_and_value_only() -> None:
    gate = value_only_gate([TONE])
    assert gate({}, {"tone": "calm"}) is None
    assert gate({}, {"tone": {"value": "calm"}}) is None


def test_type_gate_accepts_a_valid_label() -> None:
    assert type_gate([TONE])({}, {"tone": "calm"}) is None


def test_type_gate_rejects_a_wrong_label() -> None:
    reason = type_gate([TONE])({}, {"tone": "furious"})
    assert reason == "tone: 'furious' is not one of the labels ['angry', 'calm']"


def test_type_gate_rejects_a_missing_key() -> None:
    assert type_gate([TONE])({}, {"mood": "calm"}) == "tone: missing from the answer"


def test_type_gate_rejects_a_wrong_type() -> None:
    reason = type_gate([Field("n", "integer")])({}, {"n": True})
    assert reason == "n: True is not of type integer"


def test_type_gate_accepts_an_unknown_type() -> None:
    assert type_gate([Field("x", "mystery")])({}, {"x": 1}) is None


@pytest.mark.parametrize(
    ("kind", "value"),
    [
        ("string", "a"),
        ("integer", 3),
        ("float", 0.5),
        ("float", 3),
        ("number", 0.5),
        ("number", 3),
        ("boolean", False),
        ("true_or_false", True),
        ("true_or_false", {"value": True}),
        ("list", []),
        ("array", ["a"]),
        ("object", {}),
        ("decision", 1),
        ("aggregation", 1),
    ],
)
def test_mistyped_accepts_a_value_of_the_type(kind: str, value: JsonValue) -> None:
    assert mistyped(Field("x", kind), value) is None


@pytest.mark.parametrize(
    ("kind", "value"),
    [
        ("string", 7),
        ("integer", True),
        ("integer", 3.0),
        ("float", "high"),
        ("float", True),
        ("number", False),
        ("boolean", 1),
        ("true_or_false", "true"),
        ("list", "a"),
        ("array", {}),
        ("object", ["en"]),
        ("object", None),
    ],
)
def test_mistyped_rejects_a_value_of_another_type(kind: str, value: JsonValue) -> None:
    assert mistyped(Field("x", kind), value) == f"x: {value!r} is not of type {kind}"


def test_mistyped_judges_an_object_field_as_it_is_even_with_a_value_key() -> None:
    assert mistyped(Field("x", "object"), {"value": 1}) is None


@pytest.mark.parametrize("kind", ["choice", "score"])
def test_mistyped_skips_the_labels_of_a_field_that_has_none(kind: str) -> None:
    assert mistyped(Field("x", kind), "anything") is None


def test_checks_gate_passes_when_scripts_exit_zero() -> None:
    assert checks_gate(FakeScripts(ScriptResult(ok=True, output="")), ["a.py"])({}, {}) is None


def test_checks_gate_returns_the_printed_reason() -> None:
    gate = checks_gate(FakeScripts(ScriptResult(ok=False, output="too long\n")), ["a.py"])
    assert gate({}, {}) == "too long"


def test_checks_gate_names_the_script_when_it_prints_nothing() -> None:
    gate = checks_gate(FakeScripts(ScriptResult(ok=False, output="")), ["a.py"])
    assert gate({}, {}) == "a.py failed"


def test_checks_gate_sends_state_and_output() -> None:
    scripts = FakeScripts(ScriptResult(ok=True, output=""))
    checks_gate(scripts, ["a.py"])({"k": 1}, {"o": 2})
    assert scripts.calls == [("a.py", {"state": {"k": 1}, "output": {"o": 2}})]


class FakeJudge:
    def __init__(self, answer: str) -> None:
        self.answer = answer
        self.prompts: list[str] = []

    def ask(self, prompt: str) -> str:
        self.prompts.append(prompt)
        return self.answer


def test_judge_gate_passes_and_sends_the_criteria() -> None:
    judge = FakeJudge('{"pass": true, "reason": "ok"}')
    assert judge_gate(judge, "mentions the cat")({}, {"s": "cat"}) is None
    assert "mentions the cat" in judge.prompts[0]


def test_judge_gate_names_the_judge_when_its_command_did_not_run() -> None:
    class Unavailable:
        def ask(self, _prompt: str) -> str:
            raise AgentUnavailableError("no such file")

    with pytest.raises(AgentUnavailableError, match="the judge command did not run: no such file"):
        judge_gate(Unavailable(), "c")({}, {})


def test_judge_gate_returns_the_reason_when_it_rejects() -> None:
    gate = judge_gate(FakeJudge('{"pass": false, "reason": "no cat"}'), "c")
    assert gate({}, {}) == "no cat"


def test_judge_gate_rejects_an_answer_that_is_not_json() -> None:
    assert judge_gate(FakeJudge("hmm"), "c")({}, {}) == "the judge answer is not a JSON object"


def test_judge_does_not_run_when_a_check_rejects() -> None:
    judge = FakeJudge('{"pass": true}')
    gates = [
        checks_gate(FakeScripts(ScriptResult(ok=False, output="bad")), ["a.py"]),
        judge_gate(judge, "c"),
    ]
    assert run_gates(gates, {}, {}) == "bad"
    assert judge.prompts == []


def test_run_gates_stops_at_the_first_rejection() -> None:
    scripts = FakeScripts(ScriptResult(ok=True, output=""))
    gates = [type_gate([TONE]), checks_gate(scripts, ["a.py"])]
    assert run_gates(gates, {}, {"tone": "furious"}) is not None
    assert scripts.calls == []


def test_run_gates_passes_when_every_gate_passes() -> None:
    assert run_gates([type_gate([TONE])], {}, {"tone": "calm"}) is None
