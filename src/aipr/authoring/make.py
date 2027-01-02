"""aipr make: ask an agent for a procedure folder until it is valid and the caller accepts it."""

from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Literal

from aipr.authoring.answer import Rejection, Reviewer, plain_files, require_usable
from aipr.authoring.folder import FolderReader
from aipr.authoring.prompt import build_prompt
from aipr.errors import AgentUnavailableError, CallCancelledError
from aipr.ports import (
    AgentPort,
    AgentReply,
    AgentRequest,
    Cancellation,
    CandidateCheck,
    MakeAttempt,
    MakeObserver,
    Usage,
)
from aipr.resources import RESOURCE_DIRECTORIES

MakeStatus = Literal["made", "failed", "cancelled"]


@dataclass(frozen=True, kw_only=True)
class MakePorts:
    """What a make needs from outside."""

    agent: AgentPort
    """Writes the procedure."""
    check: CandidateCheck | None = None
    """The rules of the caller, after those of aipr."""
    cancellation: Cancellation | None = None
    """Asked before each attempt whether the make has to stop."""
    observer: MakeObserver | None = None


@dataclass(frozen=True, kw_only=True)
class MakeContext:
    """A text the agent gets with the description."""

    name: str
    text: str


@dataclass(frozen=True, kw_only=True)
class MakeOptions:
    """How one make goes."""

    context: tuple[MakeContext, ...] = ()
    given: Mapping[str, str] = field(default_factory=dict)
    """Files the caller provides, by their path in the folder: the agent may not write them."""
    writable: frozenset[str] = frozenset(RESOURCE_DIRECTORIES)
    """The directories where the agent may write, besides procedure.aip and aipr.toml."""
    decisions: bool = True
    """False when no decision model will run the procedure: one with a Decide is rejected."""
    max_attempts: int = 5
    make_id: str = "make"
    """The run id of the requests the agent gets."""


@dataclass(frozen=True, kw_only=True)
class MakeResult:
    """How a make ended. A make that fails is a result, not an exception."""

    status: MakeStatus
    files: Mapping[str, str]
    """The whole folder, given files included; empty unless it was made."""
    attempts: tuple[MakeAttempt, ...]


@dataclass(frozen=True)
class Outcome:
    """A make that ended: its result and what went back to the agent after each attempt."""

    result: MakeResult
    rejections: tuple[Rejection | None, ...]
    """One per attempt, in order: None for the one that was accepted."""


@dataclass
class _Journal:
    """The attempts of a make so far, told to the observer as each one ends."""

    observer: MakeObserver | None
    attempts: list[MakeAttempt] = field(default_factory=list)
    rejections: list[Rejection | None] = field(default_factory=list)

    def record(
        self,
        number: int,
        rejection: Rejection | None,
        usage: Usage | None = None,
        *,
        answered: bool = True,
    ) -> None:
        problems = () if rejection is None else rejection.problems
        attempt = MakeAttempt(number=number, problems=problems, usage=usage, answered=answered)
        self.attempts.append(attempt)
        self.rejections.append(rejection)
        if self.observer is not None:
            self.observer.notify(attempt)

    def ended(self, status: MakeStatus, files: Mapping[str, str] | None = None) -> Outcome:
        result = MakeResult(status=status, files=files or {}, attempts=tuple(self.attempts))
        return Outcome(result, tuple(self.rejections))


def _stopped(cancellation: Cancellation | None) -> bool:
    return cancellation is not None and cancellation.requested()


def _judged(
    reviewer: Reviewer, reply: AgentReply, number: int, journal: _Journal
) -> Mapping[str, str] | Rejection:
    """The verdict on an answer; when judging it raises, the observer hears of it first."""
    try:
        return reviewer.review(reply.text)
    except Exception as error:
        problem = f"the answer could not be judged: {type(error).__name__}: {error}"
        journal.record(number, Rejection((problem,), problem), reply.usage)
        raise


def make_folder(
    description: str, ports: MakePorts, options: MakeOptions, read: FolderReader
) -> Outcome:
    """Ask the agent up to `max_attempts` times; `read` checks each folder it answers with."""
    require_usable(options.given, options.writable)
    given = plain_files(options.given)
    reviewer = Reviewer(given, options.writable, read, ports.check, options.decisions)
    context = [f"Context {each.name}:\n{each.text}" for each in options.context]
    journal = _Journal(ports.observer)
    feedback: str | None = None
    for number in range(1, options.max_attempts + 1):
        if _stopped(ports.cancellation):
            return journal.ended("cancelled")
        prompt = build_prompt(
            description,
            context,
            feedback,
            given=list(given),
            writable=options.writable,
            decisions=options.decisions,
        )
        request = AgentRequest(prompt=prompt, run_id=options.make_id, step="make", attempt=number)
        try:
            reply = ports.agent.ask(request)
        except AgentUnavailableError as error:
            cause = str(error)
            journal.record(number, Rejection((cause,), cause), answered=False)
            return journal.ended("failed")
        except CallCancelledError:
            return journal.ended("cancelled")
        verdict = _judged(reviewer, reply, number, journal)
        if not isinstance(verdict, Rejection):
            journal.record(number, None, reply.usage)
            return journal.ended("made", verdict)
        journal.record(number, verdict, reply.usage)
        feedback = verdict.text
    return journal.ended("failed")
