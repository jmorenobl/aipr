"""The registry most runner tests need: an agent executor and a script executor on fakes."""

from collections.abc import Mapping

from aipr.adapters.processes import PromptAgent
from aipr.executors import AgentExecutor, Executor, ScriptExecutor, build_registry
from aipr.model import Config
from aipr.ports import PromptPort, ScriptPort
from aipr.runner import RunFailure, RunIdentity, RunResult
from aipr.version import RunVersion

VERSION = RunVersion("b" * 64, "c" * 64)
IDENTITY = RunIdentity("r1", VERSION)


def registry_for(
    agent: PromptPort, scripts: ScriptPort, config: Config, attempts: int
) -> Mapping[str, Executor]:
    executor = AgentExecutor(PromptAgent(agent), scripts, config, attempts)
    return build_registry(executor, ScriptExecutor(scripts))


def failure_of(result: RunResult) -> RunFailure:
    assert result.failure is not None
    return result.failure
