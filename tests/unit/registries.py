"""What several runner tests share: the fakes that are the same in all, and a registry on fakes."""

from collections.abc import Mapping, Sequence
from datetime import UTC, datetime

from aipr import api
from aipr.adapters.processes import PromptAgent
from aipr.execution.agent_step import AgentExecutor
from aipr.execution.executors import Executor, ScriptExecutor, build_registry
from aipr.execution.runner import RunFailure, RunIdentity, RunResult
from aipr.model import Config, JsonObject, JsonValue
from aipr.ports import PromptPort, ScriptPort, ScriptResult
from aipr.runs.version import RunVersion

VERSION = RunVersion("b" * 64, "c" * 64)
IDENTITY = RunIdentity("r1", VERSION)


class NoScripts:
    """The script port of a run that must run no script."""

    def run(
        self, script: str, _payload: JsonObject, _arguments: Sequence[str] = ()
    ) -> ScriptResult:
        raise AssertionError(f"no script expected: {script}")

    def interpreter_version(self) -> tuple[int, ...]:
        raise AssertionError("no script expected")


class FakeStore:
    """Keeps every record saved, live: the run goes on changing it."""

    def __init__(self) -> None:
        self.saved: list[JsonObject] = []

    def save(self, _run_id: str, record: JsonObject) -> None:
        self.saved.append(record)


class Store:
    """Keeps the last record of each run, live."""

    def __init__(self) -> None:
        self.runs: dict[str, api.JsonObject] = {}

    def save(self, run_id: str, record: api.JsonObject) -> None:
        self.runs[run_id] = record


class StoppedClock:
    def now(self) -> datetime:
        return datetime(2026, 1, 2, tzinfo=UTC)

    def monotonic(self) -> float:
        return 0.0


class Observer:
    def __init__(self) -> None:
        self.events: list[api.RunEvent] = []

    def notify(self, event: api.RunEvent) -> None:
        self.events.append(event)


def nested(depth: int) -> JsonValue:
    """A list inside a list, `depth` lists in all."""
    value: JsonValue = []
    for _ in range(depth - 1):
        value = [value]
    return value


def registry_for(
    agent: PromptPort, scripts: ScriptPort, config: Config, attempts: int
) -> Mapping[str, Executor]:
    executor = AgentExecutor(PromptAgent(agent), scripts, config, attempts)
    return build_registry(executor, ScriptExecutor(scripts))


def failure_of(result: RunResult) -> RunFailure:
    assert result.failure is not None
    return result.failure
