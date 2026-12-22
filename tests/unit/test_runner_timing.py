"""The step's own seconds leave out the wait for the agent, with fake clocks."""

from collections.abc import Sequence

from aipr.adapters.processes import PromptAgent
from aipr.executors import AgentExecutor, ScriptExecutor, build_registry
from aipr.model import Config, Field, JsonObject, Procedure, Step
from aipr.ports import ScriptResult
from aipr.runner import Clocks, run_procedure
from tests.unit.registries import IDENTITY


class Clock:
    def __init__(self) -> None:
        self.time = 0.0

    def __call__(self) -> float:
        return self.time


class SlowAgent:
    def __init__(self, clock: Clock) -> None:
        self.clock = clock

    def ask(self, _prompt: str) -> str:
        self.clock.time += 2.0
        return '{"summary": "ok"}'


class NoScripts:
    def run(
        self, _script: str, _payload: JsonObject, _arguments: Sequence[str] = ()
    ) -> ScriptResult:
        return ScriptResult(ok=True, output="{}")


class Store:
    def __init__(self) -> None:
        self.last: JsonObject = {}

    def save(self, _run_id: str, record: JsonObject) -> None:
        self.last = record


def test_agent_step_seconds_exclude_the_wait_for_the_agent() -> None:
    clock = Clock()
    procedure = Procedure(
        "p",
        (
            Step("start", "start", produces=(Field("text", "string"),), next_step="a"),
            Step(
                "a",
                "agent",
                instruction="x",
                produces=(Field("summary", "string"),),
                next_step="end",
            ),
            Step("end", "end", reads=("summary",)),
        ),
    )
    agent = AgentExecutor(
        PromptAgent(SlowAgent(clock)), NoScripts(), Config(()), 1, monotonic=clock
    )
    registry = build_registry(agent, ScriptExecutor(agent.scripts))
    store = Store()
    run_procedure(procedure, {"text": "t"}, registry, store, IDENTITY, Clocks(None, clock))
    trace = store.last["trace"]
    assert isinstance(trace, list)
    entry = trace[1]
    assert isinstance(entry, dict)
    assert (entry["waited_seconds"], entry["seconds"]) == (2.0, 0.0)
