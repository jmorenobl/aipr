"""One example: a procedure, what answers its steps and how its run has to end."""

import json
from collections.abc import Iterator, Mapping
from dataclasses import dataclass, field

from aipr.errors import AgentUnavailableError
from aipr.model import JsonObject
from aipr.ports import AgentPort, AgentReply, AgentRequest, DecisionPort, HttpReply

type Answers = Mapping[str, tuple[JsonObject, ...]]
"""The answers to each step, in the order it is asked."""


class _WrittenAgent:
    """Gives each step its next answer; as the judge, its next verdict."""

    def __init__(self, name: str, replies: Answers, verdicts: Answers) -> None:
        self._name = name
        self._left: dict[tuple[str, str], Iterator[JsonObject]] = {
            (role, step): iter(each)
            for role, answers in (("agent", replies), ("judge", verdicts))
            for step, each in answers.items()
        }

    def ask(self, request: AgentRequest) -> AgentReply:
        answer = next(self._left.get((request.role, request.step), iter(())), None)
        if answer is None:
            cause = f"the example {self._name} has no answer left for {request.step}"
            raise AgentUnavailableError(cause, role=request.role)
        return AgentReply(text=json.dumps(answer))


class _WrittenDecisions:
    """Gives each Decide that asks its next answers, whatever it asks."""

    def __init__(self, name: str, decisions: tuple[JsonObject, ...]) -> None:
        self._name = name
        self._left = iter(decisions)

    def post(self, url: str, body: JsonObject) -> HttpReply:
        answers = next(self._left, None)
        if answers is None:
            reason = f"the example {self._name} has no answer left for {body['model']} at {url}"
            return HttpReply(status=None, text=reason)
        return HttpReply(status=200, text=json.dumps({"model": "example", "answers": answers}))


@dataclass(frozen=True, kw_only=True)
class Example:
    """A procedure to run through your own ports, and how its run has to end."""

    name: str
    shows: str
    files: Mapping[str, str]
    """The text of each file, by its path in the procedure folder."""
    inputs: JsonObject
    result: JsonObject | None = None
    """What the run returns, or None when it has to fail."""
    failure_message: str | None = None
    """The message of the failure, when it has to fail."""
    pause_answers: JsonObject | None = None
    """The answers to its pause, or None when it does not pause."""
    replies: Answers = field(default_factory=dict)
    verdicts: Answers = field(default_factory=dict)
    decision_answers: tuple[JsonObject, ...] = ()

    def agent(self) -> AgentPort:
        """An agent, also for the judge, that gives the written answers. Use a new one per run."""
        return _WrittenAgent(self.name, self.replies, self.verdicts)

    def decisions(self) -> DecisionPort:
        """A decision model that gives the written answers. Use a new one per run."""
        return _WrittenDecisions(self.name, self.decision_answers)

    def problems(self, run_file: JsonObject) -> tuple[str, ...]:
        """What the run file, as you stored it, has that it should not; nothing if it is right."""
        failure = run_file.get("failure")
        message = failure.get("message") if isinstance(failure, dict) else None
        status = "done" if self.failure_message is None else "failed"
        found = (
            ("run", run_file.get("status"), status),
            ("result", run_file.get("result"), self.result),
            ("failure", message, self.failure_message),
        )
        return tuple(f"the {what} is {got}, not {want}" for what, got, want in found if got != want)
