"""An agent or judge command that does not run fails the step, keeping the attempts made."""

from collections.abc import Sequence

import pytest

from aipr.adapters.processes import PromptAgent
from aipr.errors import AgentUnavailableError, StepFailedError
from aipr.execution.agent_step import AgentExecutor
from aipr.model import Config, Field, JsonObject, Step, StepConfig
from aipr.ports import ScriptResult

STEP = Step("s", "agent", produces=(Field("out", "string"),), next_step="end")
CONFIG = Config((("s", StepConfig(("check.py",), judge="judge", criteria="c")),))


class Scripts:
    def run(
        self, _script: str, _payload: JsonObject, _arguments: Sequence[str] = ()
    ) -> ScriptResult:
        return ScriptResult(ok=True, output="")

    def interpreter_version(self) -> tuple[int, ...]:
        return (3, 12, 0)


class Agent:
    def __init__(self, replies: list[str]) -> None:
        self.replies = replies

    def ask(self, _prompt: str) -> str:
        if not self.replies:
            raise AgentUnavailableError("gone")
        return self.replies.pop(0)


class Judge:
    def ask(self, _prompt: str) -> str:
        raise AgentUnavailableError("no such command", role="judge")


def _failure(executor: AgentExecutor) -> StepFailedError:
    with pytest.raises(StepFailedError) as caught:
        executor(STEP, {})
    return caught.value


def test_a_judge_that_cannot_start_keeps_the_answer_it_judged() -> None:
    executor = AgentExecutor(
        PromptAgent(Agent(['{"out": "x"}'])), Scripts(), CONFIG, 3, lambda _c: PromptAgent(Judge())
    )

    failure = _failure(executor)

    assert failure.code == "server"
    assert failure.attempt_log == [
        {"answer": {"out": "x"}, "rejection": "the judge command did not run: no such command"}
    ]


def test_an_agent_that_cannot_start_keeps_no_answer_and_the_earlier_attempts() -> None:
    executor = AgentExecutor(PromptAgent(Agent(["nope"])), Scripts(), Config(), 3)

    failure = _failure(executor)

    assert failure.attempt_log == [
        {"answer": "nope", "rejection": "the answer is not a JSON object", "gate": "type"},
        {"answer": None, "rejection": "the agent command did not run: gone"},
    ]
