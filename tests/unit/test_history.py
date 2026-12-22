from aipr.execution.history import run_history
from aipr.model import Field, JsonObject, LoopPass, Procedure, Step


def _procedure() -> Procedure:
    return Procedure(
        name="p",
        steps=(
            Step("start", "start", produces=(Field("x", "string"),)),
            Step("work", "agent", reads=("x",), produces=(Field("y", "string"),)),
        ),
    )


def _entry(step: str, kind: str, passes: list[JsonObject], status: str = "ok") -> JsonObject:
    entry: JsonObject = {
        "step": step,
        "kind": kind,
        "status": status,
        "input": {},
        "result": {},
    }
    if passes:
        entry["pass"] = passes[-1]["pass"]
        entry["passes"] = list(passes)
    return entry


def test_history_keeps_finished_steps_in_trace_order() -> None:
    trace = [_entry("start", "start", []), _entry("work", "agent", [])]
    history = run_history(trace, _procedure(), [])
    assert [item["step"] for item in history] == ["start", "work"]
    assert history[1]["kind"] == "Task_Agent"
    assert set(history[0]) == {"step", "kind", "pass", "passes", "input", "result"}


def test_history_skips_failed_steps_and_loop_closings() -> None:
    trace = [_entry("work", "agent", [], "failed"), _entry("each", "loop", [])]
    assert run_history(trace, _procedure(), []) == ()


def test_history_numbers_passes_from_zero() -> None:
    trace = [_entry("work", "agent", [{"loop": "each", "pass": 2}])]
    history = run_history(trace, _procedure(), [LoopPass("each", 3, 3)])
    assert history[0]["pass"] == 1
    assert history[0]["passes"] == [{"loop": "each", "pass": 1}]


def test_history_hides_other_passes_of_the_for() -> None:
    trace = [
        _entry("work", "agent", [{"loop": "each", "pass": 1}]),
        _entry("work", "agent", [{"loop": "each", "pass": 2}]),
    ]
    history = run_history(trace, _procedure(), [LoopPass("each", 2, 2, "For")])
    assert [item["pass"] for item in history] == [1]


def test_history_shows_earlier_passes_of_a_loop() -> None:
    trace = [_entry("work", "agent", [{"loop": "each", "pass": 1}])]
    history = run_history(trace, _procedure(), [LoopPass("each", 2, 2)])
    assert len(history) == 1


def test_history_shows_all_passes_of_the_for_after_it() -> None:
    trace = [
        _entry("work", "agent", [{"loop": "each", "pass": 1}]),
        _entry("work", "agent", [{"loop": "each", "pass": 2}]),
    ]
    assert len(run_history(trace, _procedure(), [])) == 2


def test_history_shows_for_passes_of_an_earlier_outer_pass_only() -> None:
    trace = [
        _entry("work", "agent", [{"loop": "outer", "pass": 1}, {"loop": "each", "pass": 1}]),
        _entry("work", "agent", [{"loop": "outer", "pass": 2}, {"loop": "each", "pass": 1}]),
    ]
    here = [LoopPass("outer", 2, 2), LoopPass("each", 2, 2, "For")]
    history = run_history(trace, _procedure(), here)
    assert [item["passes"] for item in history] == [
        [{"loop": "outer", "pass": 0}, {"loop": "each", "pass": 0}]
    ]
