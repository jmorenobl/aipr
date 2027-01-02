"""Interfaces the core needs from the outside world; adapters implement them.

The agent, the judge, the scripts and the decision model may raise CallCancelledError, when the
caller stopped the call under way.
"""

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from typing import Literal, Protocol, runtime_checkable

from aipr.model import JsonObject, LoopPass


@dataclass(frozen=True, kw_only=True)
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


@dataclass(frozen=True, kw_only=True)
class LoopPosition:
    """A pass under way, from 1."""

    loop: str
    number: int


def loop_positions(passes: Iterable[LoopPass]) -> tuple[LoopPosition, ...]:
    """The passes under way as the ports and the observer are told them."""
    return tuple(LoopPosition(loop=each.loop, number=each.number) for each in passes)


@dataclass(frozen=True, kw_only=True)
class Reference:
    """A file the agent may open, by its path in the procedure folder."""

    path: str
    description: str


@dataclass(frozen=True, kw_only=True)
class AgentRequest:
    """One question of a run. New fields may be added."""

    prompt: str
    run_id: str
    step: str
    attempt: int
    role: Literal["agent", "judge"] = "agent"
    passes: tuple[LoopPosition, ...] = ()
    """The loops around the step, outermost first."""
    references: tuple[Reference, ...] = ()
    """Empty for a judge."""


@dataclass(frozen=True, kw_only=True)
class Usage:
    """The tokens and the cost of one call; None is what is not known, never a zero."""

    input_tokens: int | None = None
    output_tokens: int | None = None
    cache_read_input_tokens: int | None = None
    cache_creation_input_tokens: int | None = None
    cost_usd: float | None = None


@dataclass(frozen=True, kw_only=True)
class AgentReply:
    """What the agent printed."""

    text: str
    usage: Usage | None = None
    """What the call used, or None when it was not measured."""


class AgentPort(Protocol):
    """Answers a question of a run; AgentUnavailableError when it could not answer at all."""

    def ask(self, request: AgentRequest) -> AgentReply: ...


class PromptPort(Protocol):
    """Sends a bare prompt and returns the printed text, for calls that belong to no run and no
    step, such as those of the skill arm of the bench."""

    def ask(self, prompt: str) -> str: ...


class Clock(Protocol):
    """The clocks of a run."""

    def now(self) -> datetime:
        """The wall-clock time, with its zone."""
        ...

    def monotonic(self) -> float:
        """Seconds from a clock that never goes back."""
        ...


class ScriptPort(Protocol):
    """Runs a script of the procedure folder with a JSON payload on stdin."""

    def run(
        self, script: str, payload: JsonObject, arguments: Sequence[str] = ()
    ) -> ScriptResult: ...

    def interpreter_version(self) -> tuple[int, ...]:
        """The version of the python that runs the scripts."""
        ...


@dataclass(frozen=True, kw_only=True)
class HttpReply:
    """The HTTP status and text of a reply, or `status` None and the reason if nobody answered."""

    status: int | None
    text: str


class DecisionPort(Protocol):
    """Posts a JSON body to the decision model's url."""

    def post(self, url: str, body: JsonObject) -> HttpReply: ...


class Cancellation(Protocol):
    """Says whether the caller wants the run to stop."""

    def requested(self) -> bool: ...


@dataclass(frozen=True, kw_only=True)
class MakeCandidate:
    """A valid folder that an agent wrote, before the caller accepts it."""

    files: Mapping[str, str]
    """The whole folder: the files of the agent and the given ones."""
    graph: JsonObject


class CandidateCheck(Protocol):
    """The rules of the caller, asked only about a folder that is valid."""

    def problems(self, candidate: MakeCandidate) -> Sequence[str]:
        """What is wrong, as the agent is to read it; nothing when the folder is accepted."""
        ...


@dataclass(frozen=True, kw_only=True)
class MakeAttempt:
    """One question to the agent and what became of its answer."""

    number: int
    problems: tuple[str, ...] = ()
    """Empty when the answer was accepted."""
    usage: Usage | None = None
    """What the call used, or None when it was not measured."""
    answered: bool = True
    """False when the agent could not answer at all: its cause is the only problem."""


class MakeObserver(Protocol):
    """Is told each attempt of a make when it ends."""

    def notify(self, attempt: MakeAttempt) -> None: ...


class RunStore(Protocol):
    """Persists the run file."""

    def save(self, run_id: str, record: JsonObject) -> None: ...


@runtime_checkable
class PauseStore(RunStore, Protocol):
    """A store that can also save in one step, only while the run is still paused at a pause."""

    def save_if_paused(self, run_id: str, record: JsonObject, pause_id: int) -> bool:
        """Save `record` if the stored run is paused at pause `pause_id`; say whether it did."""
        ...
