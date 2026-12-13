"""Unit tests of the gates, with an in-memory fake of the script port."""

from aipr.gates import checks_gate, run_gates, type_gate
from aipr.model import Field, JsonObject
from aipr.ports import ScriptResult


class FakeScripts:
    def __init__(self, result: ScriptResult) -> None:
        self.result = result
        self.calls: list[tuple[str, JsonObject]] = []

    def run(self, script: str, payload: JsonObject) -> ScriptResult:
        self.calls.append((script, payload))
        return self.result


TONE = Field("tone", "choice", labels=("angry", "calm"))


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


def test_checks_gate_passes_when_scripts_exit_zero() -> None:
    assert checks_gate(FakeScripts(ScriptResult(True, "")), ["a.py"])({}, {}) is None


def test_checks_gate_returns_the_printed_reason() -> None:
    gate = checks_gate(FakeScripts(ScriptResult(False, "too long\n")), ["a.py"])
    assert gate({}, {}) == "too long"


def test_checks_gate_names_the_script_when_it_prints_nothing() -> None:
    gate = checks_gate(FakeScripts(ScriptResult(False, "")), ["a.py"])
    assert gate({}, {}) == "a.py failed"


def test_checks_gate_sends_state_and_output() -> None:
    scripts = FakeScripts(ScriptResult(True, ""))
    checks_gate(scripts, ["a.py"])({"k": 1}, {"o": 2})
    assert scripts.calls == [("a.py", {"state": {"k": 1}, "output": {"o": 2}})]


def test_run_gates_stops_at_the_first_rejection() -> None:
    scripts = FakeScripts(ScriptResult(True, ""))
    gates = [type_gate([TONE]), checks_gate(scripts, ["a.py"])]
    assert run_gates(gates, {}, {"tone": "furious"}) is not None
    assert scripts.calls == []


def test_run_gates_passes_when_every_gate_passes() -> None:
    assert run_gates([type_gate([TONE])], {}, {"tone": "calm"}) is None
