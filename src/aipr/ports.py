"""Interfaces the core needs from the outside world; adapters implement them."""

from dataclasses import dataclass
from typing import Protocol

from aipr.model import JsonObject


@dataclass(frozen=True)
class ScriptResult:
    """What a script printed and whether it exited with code 0."""

    ok: bool
    output: str


class AgentPort(Protocol):
    """Sends one prompt to an agent and returns what it printed."""

    def ask(self, prompt: str) -> str: ...


class ScriptPort(Protocol):
    """Runs a script of the procedure folder with a JSON payload on stdin."""

    def run(self, script: str, payload: JsonObject) -> ScriptResult: ...


class RunStore(Protocol):
    """Persists the run file."""

    def save(self, run_id: str, record: JsonObject) -> None: ...
