"""The events a run tells its observer, with in-memory fakes of the ports."""

from collections.abc import Sequence
from dataclasses import replace

import pytest

from aipr.adapters.processes import PromptAgent
from aipr.errors import AgentUnavailableError
from aipr.execution.agent_step import AgentExecutor
from aipr.execution.events import (
    AttemptAccepted,
    AttemptRejected,
    NullObserver,
    RunEvent,
    RunFinished,
    StepFinished,
    StepStarted,
)
from aipr.execution.executors import ScriptExecutor, build_registry
from aipr.execution.runner import RunResult, run_procedure
from aipr.model import Config, Field, JsonObject, Procedure, Step, StepConfig
from aipr.ports import ScriptResult
from tests.unit.registries import IDENTITY

START = Step("start", "start", produces=(Field("text", "string"),), next_step="summarise")
SUMMARISE = Step(
    "summarise",
    "agent",
    instruction="Summarise: {text}",
    reads=("text",),
    produces=(Field("summary", "string"),),
    next_step="end",
)
END = Step("end", "end", reads=("summary",))
PROCEDURE = Procedure("summary", (START, SUMMARISE, END))
CHECKED = Config((("summarise", StepConfig(checks=("short.py",))),))


class Agent:
    """Answers in order and repeats the last answer."""

    def __init__(self, *answers: str) -> None:
        self.answers = list(answers)
        self.asked = 0

    def ask(self, _prompt: str) -> str:
        self.asked += 1
        return self.answers[min(self.asked, len(self.answers)) - 1]


class Scripts:
    def __init__(self, ok: bool = True, output: str = "") -> None:
        self.result = ScriptResult(ok=ok, output=output)

    def run(
        self, _script: str, _payload: JsonObject, _arguments: Sequence[str] = ()
    ) -> ScriptResult:
        return self.result

    def interpreter_version(self) -> tuple[int, ...]:
        return (3, 12, 0)


class Store:
    def __init__(self) -> None:
        self.saved = 0

    def save(self, _run_id: str, _record: JsonObject) -> None:
        self.saved += 1


class Observer:
    """Keeps each event with how many run files had been saved when it came."""

    def __init__(
        self,
        store: Store,
        raises_at: type[RunEvent] | tuple[type[RunEvent], ...] = (),
        error: Exception | None = None,
    ) -> None:
        self.store = store
        self.raises_at = raises_at
        self.error = error or RuntimeError("queue full")
        self.events: list[RunEvent] = []
        self.saved_at: list[int] = []

    def notify(self, event: RunEvent) -> None:
        self.events.append(event)
        self.saved_at.append(self.store.saved)
        if isinstance(event, self.raises_at):
            raise self.error


def _run(agent: Agent, scripts: Scripts, observer: Observer, config: Config = CHECKED) -> RunResult:
    executor = AgentExecutor(PromptAgent(agent), scripts, config, 2, observer=observer)
    registry = build_registry(executor, ScriptExecutor(scripts))
    identity = replace(IDENTITY, observer=observer)
    return run_procedure(PROCEDURE, {"text": "hi"}, registry, observer.store, identity)


def _observed(
    agent: Agent, scripts: Scripts | None = None, config: Config = CHECKED
) -> tuple[Observer, RunResult]:
    observer = Observer(Store())
    result = _run(agent, scripts or Scripts(), observer, config)
    return observer, result


def test_a_run_tells_every_step_and_then_the_end_of_the_run() -> None:
    observer, _result = _observed(Agent('{"summary": "ok"}'))

    assert observer.events == [
        StepStarted(run_id="r1", step="start", kind="start"),
        StepFinished(run_id="r1", step="start", status="ok"),
        StepStarted(run_id="r1", step="summarise", kind="agent"),
        AttemptAccepted(run_id="r1", step="summarise", attempt=1),
        StepFinished(run_id="r1", step="summarise", status="ok"),
        StepStarted(run_id="r1", step="end", kind="end"),
        StepFinished(run_id="r1", step="end", status="ok"),
        RunFinished(run_id="r1", status="done"),
    ]


def test_a_step_is_told_as_finished_after_its_run_file_is_saved() -> None:
    observer, _result = _observed(Agent('{"summary": "ok"}'))

    finished = [
        saved
        for event, saved in zip(observer.events, observer.saved_at, strict=True)
        if isinstance(event, StepFinished)
    ]
    assert finished == [1, 2, 3]


def test_an_attempt_a_check_rejects_names_the_check_gate() -> None:
    observer, _result = _observed(
        Agent('{"summary": "long"}', '{"summary": "ok"}'), Scripts(ok=False, output="too long")
    )

    rejected = [event for event in observer.events if isinstance(event, AttemptRejected)]
    assert rejected == [
        AttemptRejected(run_id="r1", step="summarise", attempt=1, gate="check", reason="too long"),
        AttemptRejected(run_id="r1", step="summarise", attempt=2, gate="check", reason="too long"),
    ]


def test_an_answer_that_is_not_a_json_object_is_rejected_by_the_type_gate() -> None:
    observer, _result = _observed(Agent("sorry", '{"summary": "ok"}'))

    assert observer.events[3] == AttemptRejected(
        run_id="r1",
        step="summarise",
        attempt=1,
        gate="type",
        reason="the answer is not a JSON object",
    )


def test_an_answer_of_the_wrong_type_is_rejected_by_the_type_gate() -> None:
    observer, _result = _observed(Agent('{"summary": 3}', '{"summary": "ok"}'))

    rejected = [event for event in observer.events if isinstance(event, AttemptRejected)]
    assert [event.gate for event in rejected] == ["type"]


def test_a_judge_that_rejects_is_named() -> None:
    config = Config((("summarise", StepConfig(judge="judge", criteria="polite")),))
    judge = Agent('{"pass": false, "reason": "curt"}', '{"pass": true}')
    observer = Observer(Store())
    executor = AgentExecutor(
        PromptAgent(Agent('{"summary": "x"}')),
        Scripts(),
        config,
        2,
        lambda _name: PromptAgent(judge),
        observer=observer,
    )

    executor(SUMMARISE, {"text": "hi"})

    assert [type(event) for event in observer.events] == [AttemptRejected, AttemptAccepted]
    first = observer.events[0]
    assert isinstance(first, AttemptRejected)
    assert (first.gate, first.reason) == ("judge", "curt")


def test_a_run_that_fails_tells_the_failed_step_and_the_end_of_the_run() -> None:
    observer, result = _observed(Agent('{"summary": "long"}'), Scripts(ok=False, output="no"))

    assert (result.status, observer.events[-2:]) == (
        "failed",
        [
            StepFinished(run_id="r1", step="summarise", status="failed"),
            RunFinished(run_id="r1", status="failed"),
        ],
    )


def test_an_observer_that_raises_stops_the_run_where_it_raised() -> None:
    observer = Observer(Store(), raises_at=StepStarted)

    with pytest.raises(RuntimeError, match="queue full"):
        _run(Agent('{"summary": "ok"}'), Scripts(), observer)

    assert (len(observer.events), observer.store.saved) == (1, 0)


def test_a_run_that_raises_has_no_end_of_run_event() -> None:
    observer = Observer(Store(), raises_at=AttemptAccepted)

    with pytest.raises(RuntimeError):
        _run(Agent('{"summary": "ok"}'), Scripts(), observer)

    assert not any(isinstance(event, RunFinished) for event in observer.events)


def test_the_observer_that_does_nothing_takes_every_event() -> None:
    told = NullObserver().notify(RunFinished(run_id="r1", status="done"))

    assert told is None


@pytest.mark.parametrize("answer", ["sorry", '{"summary": 3}', '{"summary": "ok"}'])
def test_an_agent_error_the_observer_raises_is_not_read_as_the_agents(answer: str) -> None:
    observer = Observer(
        Store(),
        raises_at=(AttemptRejected, AttemptAccepted),
        error=AgentUnavailableError("the observer's own"),
    )

    with pytest.raises(AgentUnavailableError, match="the observer's own"):
        _run(Agent(answer), Scripts(), observer)
