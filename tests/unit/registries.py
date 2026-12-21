"""The registry most runner tests need: an agent executor and a script executor on fakes."""

from collections.abc import Mapping

from aipr.executors import AgentExecutor, Executor, ScriptExecutor, build_registry
from aipr.model import Config
from aipr.ports import AgentPort, ScriptPort


def registry_for(
    agent: AgentPort, scripts: ScriptPort, config: Config, attempts: int
) -> Mapping[str, Executor]:
    return build_registry(AgentExecutor(agent, scripts, config, attempts), ScriptExecutor(scripts))
