"""What an observer is told while a run goes on."""

from dataclasses import dataclass
from typing import Literal, Protocol

from aipr.ports import LoopPosition


@dataclass(frozen=True, kw_only=True)
class StepStarted:
    """A step is about to run."""

    run_id: str
    step: str
    kind: str
    passes: tuple[LoopPosition, ...] = ()


@dataclass(frozen=True, kw_only=True)
class AttemptRejected:
    """A gate rejected an attempt."""

    run_id: str
    step: str
    attempt: int
    gate: Literal["type", "check", "judge"]
    reason: str
    passes: tuple[LoopPosition, ...] = ()


@dataclass(frozen=True, kw_only=True)
class AttemptAccepted:
    """Every gate accepted an attempt."""

    run_id: str
    step: str
    attempt: int
    passes: tuple[LoopPosition, ...] = ()


@dataclass(frozen=True, kw_only=True)
class StepFinished:
    """A step ended and the run file already holds it."""

    run_id: str
    step: str
    status: Literal["ok", "failed", "cancelled"]
    passes: tuple[LoopPosition, ...] = ()


@dataclass(frozen=True, kw_only=True)
class RunFinished:
    """The run ended and its last run file is saved."""

    run_id: str
    status: Literal["done", "failed", "cancelled", "paused"]


type RunEvent = StepStarted | AttemptRejected | AttemptAccepted | StepFinished | RunFinished


class RunObserver(Protocol):
    """Is told each event of a run, in order; an exception it raises stops the run."""

    def notify(self, event: RunEvent) -> None: ...


class NullObserver:
    """The observer of a run nobody follows: it is told everything and does nothing."""

    def notify(self, _event: RunEvent) -> None:
        return None
