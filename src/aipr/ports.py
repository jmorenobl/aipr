"""Interfaces the core needs from the outside world; adapters implement them."""

from collections.abc import Sequence
from dataclasses import dataclass
from typing import Protocol

from aipr.model import JsonObject


@dataclass(frozen=True)
class ScriptResult:
    """What a script printed and whether it exited with code 0."""

    ok: bool
    output: str
    exit_code: int = 0
    stderr: str = ""
    timed_out: float | None = None
    """The seconds the script had when it was stopped for running past them."""


def exit_reason(command: str, exit_code: int, stderr: str) -> str:
    """`<command> exited with code <n>`, then the last line of stderr when there is one."""
    last_line = stderr.strip().splitlines()[-1:]
    exited = f"{command} exited with code {exit_code}"
    return ": ".join([exited, *(line.strip() for line in last_line)])


class AgentPort(Protocol):
    """Sends one prompt to an agent and returns what it printed."""

    def ask(self, prompt: str) -> str: ...


class ScriptPort(Protocol):
    """Runs a script of the procedure folder with a JSON payload on stdin."""

    def run(
        self, script: str, payload: JsonObject, arguments: Sequence[str] = ()
    ) -> ScriptResult: ...

    def interpreter_version(self) -> tuple[int, ...]:
        """The version of the python that runs the scripts."""
        ...


@dataclass(frozen=True)
class HttpReply:
    """The HTTP status and text of a reply, or `status` None and the reason if nobody answered."""

    status: int | None
    text: str


class DecisionPort(Protocol):
    """Posts a JSON body to the decision model's url."""

    def post(self, url: str, body: JsonObject) -> HttpReply: ...


class RunStore(Protocol):
    """Persists the run file."""

    def save(self, run_id: str, record: JsonObject) -> None: ...
