"""Unit tests of a run the caller asks to stop, with in-memory fakes of the ports."""

from collections.abc import Sequence

import pytest

from aipr.errors import UsageError
from aipr.events import RunEvent, RunFinished, StepStarted
from aipr.model import Config, Field, JsonObject, Procedure, Step
from aipr.ports import ScriptResult
from aipr.runner import RunIdentity, RunResult, run_procedure
from tests.unit.registries import IDENTITY, VERSION, registry_for

START = Step("start", "start", produces=(Field("text", "string"),), next_step="summarise")
SUMMARISE = Step(
    "summarise",
    "agent",
    instruction="Summarise: {text}",
    reads=("text",),
    produces=(Field("summary", "string", "The summary."),),
    next_step="end",
)
END = Step("end", "end", reads=("summary",))
PROCEDURE = Procedure("summary", (START, SUMMARISE, END))


class OneAnswerAgent:
    def __init__(self) -> None:
        self.prompts: list[str] = []

    def ask(self, prompt: str) -> str:
        self.prompts.append(prompt)
        return '{"summary": "ok"}'


class NoScripts:
    def run(
        self, script: str, _payload: JsonObject, _arguments: Sequence[str] = ()
    ) -> ScriptResult:
        raise AssertionError(f"no script expected: {script}")


class Store:
    def __init__(self) -> None:
        self.saved: list[JsonObject] = []

    def save(self, _run_id: str, record: JsonObject) -> None:
        self.saved.append(record)


class Observer:
    def __init__(self) -> None:
        self.events: list[RunEvent] = []

    def notify(self, event: RunEvent) -> None:
        self.events.append(event)


class AskedFromStep:
    """Says yes once the observer saw `step` start, or from the start when `step` is None."""

    def __init__(self, observer: Observer, step: str | None) -> None:
        self.observer = observer
        self.step = step

    def requested(self) -> bool:
        if self.step is None:
            return True
        return any(
            isinstance(event, StepStarted) and event.step == self.step
            for event in self.observer.events
        )


def _run(step: str | None, inputs: JsonObject) -> tuple[RunResult, Store, Observer, OneAnswerAgent]:
    store = Store()
    observer = Observer()
    agent = OneAnswerAgent()
    registry = registry_for(agent, NoScripts(), Config(()), 3)
    identity = RunIdentity("r1", VERSION, observer, AskedFromStep(observer, step))
    result = run_procedure(PROCEDURE, inputs, registry, store, identity)
    return result, store, observer, agent


def _steps(store: Store) -> list[object]:
    trace = store.saved[-1]["trace"]
    assert isinstance(trace, list)
    return [entry["step"] for entry in trace if isinstance(entry, dict)]


def test_run_cancelled_during_a_step_ends_after_it() -> None:
    result, store, _observer, _agent = _run("start", {"text": "hi"})
    assert (result.status, _steps(store)) == ("cancelled", ["start"])


def test_cancelled_run_has_no_result_and_no_failure() -> None:
    result, store, _observer, _agent = _run("start", {"text": "hi"})
    saved = store.saved[-1]
    assert (result.result, result.failure, "failure" in saved) == (None, None, False)


def test_cancelled_run_file_is_not_done() -> None:
    _result, store, _observer, _agent = _run("start", {"text": "hi"})
    saved = store.saved[-1]
    assert (saved["status"], saved["done"], saved["result"]) == ("cancelled", False, None)


def test_run_cancelled_before_start_runs_nothing() -> None:
    result, store, observer, agent = _run(None, {"text": "hi"})
    assert (result.status, store.saved[-1]["trace"], agent.prompts) == ("cancelled", [], [])
    assert observer.events == [RunFinished(run_id="r1", status="cancelled")]


def test_bad_inputs_are_refused_before_the_cancellation_counts() -> None:
    with pytest.raises(UsageError, match="missing input: text"):
        _run(None, {})


def test_run_cancelled_while_its_last_step_ends_is_done() -> None:
    result, _store, _observer, _agent = _run("end", {"text": "hi"})
    assert result.status == "done"


def test_run_without_cancellation_is_done() -> None:
    registry = registry_for(OneAnswerAgent(), NoScripts(), Config(()), 3)
    result = run_procedure(PROCEDURE, {"text": "hi"}, registry, Store(), IDENTITY)
    assert result.status == "done"
