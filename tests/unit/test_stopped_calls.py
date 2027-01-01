"""A port that says the caller stopped its call: the step and the run are cancelled, not failed."""

from collections.abc import Sequence
from copy import deepcopy
from dataclasses import replace
from pathlib import Path

import pytest

from aipr import api
from tests.unit.registries import StoppedClock

PROCEDURE = """\
Procedure work "Measure, decide and write."
Requires python 3.10

Start "Input." {
  text: string "The text."
  Next_Step measure
}

Execute measure "Measure." {
  Read text
  Run_Script scripts/measure.py
  Produce size: integer "The size."
  Next_Step pick
}

Decide pick "Pick." {
  Read text
  Answer_Questions {
    urgent: true_or_false "Is it urgent?"
  }
  Produce verdict
  Next_Step write
}

Task_Agent write "Write about {text}." {
  Read text
  Produce note: string "A note."
  Next_Step end
}

End "Output." {
  Read note
}
"""
CONFIG = """\
[steps.write]
checks = ["scripts/check.py"]
judge = "judge-model"
criteria = "It is polite."
"""
PAUSING = f"{CONFIG}pause = true\n"
MODEL = api.DecisionModel(url="http://127.0.0.1/", model="m")
OPTIONS = api.RunOptions(run_id="r1", decision_model=MODEL, record_times=False)
GOOD = {"note": "ok"}


class Ports:
    """Every port of a run; the one named `stops` is stopped by the caller, once."""

    def __init__(self, stops: str) -> None:
        self.stops = stops
        self.calls: list[str] = []
        self.saved: list[api.JsonObject] = []

    def _called(self, name: str) -> None:
        self.calls.append(name)
        if name == self.stops:
            self.stops = ""
            raise api.CallCancelledError("stopped")

    def ask(self, request: api.AgentRequest) -> api.AgentReply:
        self._called(request.role)
        text = '{"note": "ok"}' if request.role == "agent" else '{"pass": true}'
        return api.AgentReply(text=text, usage=api.Usage(input_tokens=7))

    def run(
        self, script: str, _payload: api.JsonObject, _arguments: Sequence[str] = ()
    ) -> api.ScriptResult:
        self._called(script)
        return api.ScriptResult(ok=True, output='{"size": 2}')

    def interpreter_version(self) -> tuple[int, ...]:
        return (3, 12, 0)

    def post(self, _url: str, _body: api.JsonObject) -> api.HttpReply:
        self._called("decisions")
        text = '{"answers": {"urgent": {"type": "noul", "noul": 0.9}}}'
        return api.HttpReply(status=200, text=text)

    def save(self, _run_id: str, record: api.JsonObject) -> None:
        self.saved.append(deepcopy(record))

    def save_if_paused(self, _run_id: str, record: api.JsonObject, _pause_id: int) -> bool:
        self.saved.append(deepcopy(record))
        return True

    def all(self, observer: api.RunObserver | None = None) -> api.RunPorts:
        return api.RunPorts(
            observer=observer,
            agent=self,
            scripts=self,
            store=self,
            clock=StoppedClock(),
            decisions=self,
            judge_for=lambda _text: self,
        )


def _folder(root: Path, config: str = CONFIG) -> api.LoadedProcedure:
    (root / "scripts").mkdir()
    for name in ("measure", "check"):
        (root / "scripts" / f"{name}.py").write_text("", encoding="utf-8")
    (root / "procedure.aip").write_text(PROCEDURE, encoding="utf-8")
    (root / "aipr.toml").write_text(config, encoding="utf-8")
    return api.load(root)


def _last_entry(record: api.JsonObject) -> api.JsonObject:
    trace = record["trace"]
    assert isinstance(trace, list)
    entry = trace[-1]
    assert isinstance(entry, dict)
    return entry


@pytest.mark.parametrize(
    ("stops", "step", "attempts"),
    [
        ("scripts/measure.py", "measure", 0),
        ("decisions", "pick", 0),
        ("agent", "write", 0),
        ("scripts/check.py", "write", 1),
        ("judge", "write", 1),
    ],
)
def test_a_stopped_call_cancels_the_run_and_a_resume_ends_it(
    tmp_path: Path, stops: str, step: str, attempts: int
) -> None:
    loaded, ports = _folder(tmp_path), Ports(stops)

    cut = api.run(loaded, {"text": "Hi"}, ports.all(), OPTIONS)
    entry = _last_entry(ports.saved[-1])

    assert (cut.status, cut.failure, ports.saved[-1]["status"]) == ("cancelled", None, "cancelled")
    assert (entry["step"], entry["status"], entry["attempts"]) == (step, "cancelled", attempts)
    assert ports.calls.count(stops) == 1

    done = api.resume(loaded, ports.saved[-1], ports.all(), OPTIONS)

    assert (done.status, done.result) == ("done", GOOD)


def test_the_answer_whose_gates_were_stopped_is_logged_with_what_it_used(tmp_path: Path) -> None:
    ports = Ports("judge")

    api.run(_folder(tmp_path), {"text": "Hi"}, ports.all(), OPTIONS)

    log = _last_entry(ports.saved[-1])["log"]
    assert isinstance(log, list)
    assert isinstance(log[0], dict)
    usage = log[0].pop("usage")
    assert isinstance(usage, dict)
    assert usage["input_tokens"] == 7
    assert log == [{"answer": GOOD, "rejection": "the caller stopped the call"}]


def test_a_judge_stopped_on_the_answers_to_a_pause_leaves_the_pause(tmp_path: Path) -> None:
    loaded, ports = _folder(tmp_path, PAUSING), Ports("judge")
    api.run(loaded, {"text": "Hi"}, ports.all(), OPTIONS)
    saves = len(ports.saved)
    answers = api.PauseAnswers(pause_id=1, answers={"0": GOOD})

    with pytest.raises(api.CallCancelledError):
        api.resume(loaded, ports.saved[-1], ports.all(), OPTIONS, answers)

    assert len(ports.saved) == saves
    assert api.resume(loaded, ports.saved[-1], ports.all(), OPTIONS, answers).status == "done"


class StoppingObserver:
    def notify(self, event: api.RunEvent) -> None:
        if isinstance(event, api.AttemptAccepted):
            raise api.CallCancelledError("not a port")


def test_an_observer_that_raises_it_is_no_port_and_the_error_comes_out(tmp_path: Path) -> None:
    ports = Ports("")

    with pytest.raises(api.CallCancelledError, match="not a port"):
        api.run(_folder(tmp_path), {"text": "Hi"}, ports.all(StoppingObserver()), OPTIONS)

    assert ports.saved[-1]["status"] == "running"


class StoppedAtTheSecond:
    """An agent whose first answer is no good and whose second call the caller stops."""

    def ask(self, request: api.AgentRequest) -> api.AgentReply:
        if request.attempt > 1:
            raise api.CallCancelledError("stopped")
        return api.AgentReply(text="no JSON")


def test_a_second_attempt_that_is_stopped_keeps_the_first(tmp_path: Path) -> None:
    ports = Ports("")

    cut = api.run(
        _folder(tmp_path),
        {"text": "Hi"},
        replace(ports.all(), agent=StoppedAtTheSecond()),
        OPTIONS,
    )

    entry = _last_entry(ports.saved[-1])
    assert (cut.status, entry["status"], entry["attempts"]) == ("cancelled", "cancelled", 1)
