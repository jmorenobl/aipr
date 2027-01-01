"""The aipr exception hierarchy; only the CLI turns these into messages and exit codes."""

from dataclasses import dataclass
from functools import partial
from typing import TYPE_CHECKING, Literal

if TYPE_CHECKING:
    from aipr.model import JsonValue


class AiprError(Exception):
    """Base class of every error aipr raises on purpose."""


@dataclass(frozen=True, kw_only=True)
class Diagnostic:
    """One finding about a procedure folder, as data."""

    severity: Literal["error", "warning", "info"]
    code: str
    message: str
    """The text without `procedure.aip:<line>: error <code>: `."""
    file: str | None = None
    line: int | None = None


def diagnostic_text(found: Diagnostic) -> str:
    """The one place where a diagnostic becomes text: `[<file>[:<line>]: ]<severity> <code>: …`."""
    if found.file is None:
        where = ""
    elif found.line is None:
        where = f"{found.file}: "
    else:
        where = f"{found.file}:{found.line}: "
    return f"{where}{found.severity} {found.code}: {found.message}"


class ProcedureError(AiprError):
    """The procedure folder is not valid (exit code 1); it always carries a diagnostic."""

    def __init__(self, first: Diagnostic, *others: Diagnostic) -> None:
        super().__init__(diagnostic_text(first))
        self.diagnostics: tuple[Diagnostic, ...] = (first, *others)
        """What is wrong with the folder, as data."""

    def __reduce__(self) -> "tuple[type[ProcedureError], tuple[Diagnostic, ...]]":
        """Built again from its diagnostics, so it can cross to another process."""
        return type(self), self.diagnostics


def error_diagnostic(file: str | None, line: int | None, problem: str) -> Diagnostic:
    """An error; `problem` is `<code>: <message>`."""
    code, _, message = problem.partition(": ")
    return Diagnostic(severity="error", code=code, message=message, file=file, line=line)


def line_diagnostic(line: int, problem: str) -> Diagnostic:
    """An error at a line of procedure.aip; `problem` is `<code>: <message>`."""
    return error_diagnostic("procedure.aip", line, problem)


def diagnostic(line: int, problem: str) -> ProcedureError:
    """A ProcedureError at a line of procedure.aip; `problem` is `<code>: <message>`."""
    return ProcedureError(line_diagnostic(line, problem))


def folder_diagnostic(problem: str) -> ProcedureError:
    """A ProcedureError about the procedure folder as a whole, with no line to point at."""
    return ProcedureError(error_diagnostic(None, None, problem))


def config_diagnostic(problem: str) -> ProcedureError:
    """A ProcedureError about aipr.toml; `problem` is `<code>: <message>`."""
    return ProcedureError(error_diagnostic("aipr.toml", None, problem))


class UsageError(AiprError):
    """The command line or the inputs are not valid (exit code 3)."""


@dataclass(frozen=True)
class AnswerProblem:
    """One fault of the answers to a pause, as data."""

    task: int
    key: str | None
    gate: Literal["type", "check", "judge"]
    message: str


class AnswersRefusedError(UsageError):
    """The answers to a pause were refused whole; the pause stands."""

    problems: tuple[AnswerProblem, ...]

    def __init__(self, pause_id: int, problems: tuple[AnswerProblem, ...]) -> None:
        lines = [f"task {each.task}: {each.message}" for each in problems]
        super().__init__("\n".join([f"the answers to pause {pause_id} were refused:", *lines]))
        self.pause_id = pause_id
        self.problems = problems

    def __reduce__(
        self,
    ) -> "tuple[type[AnswersRefusedError], tuple[int, tuple[AnswerProblem, ...]]]":
        """Built again from its pause and problems, so it can be copied and cross processes."""
        return type(self), (self.pause_id, self.problems)


class RunFailedError(AiprError):
    """Base class of the errors that stop a run or a make that had started (exit code 2)."""


class MakeFailedError(RunFailedError):
    """The agent never produced a valid procedure; the message holds every attempt."""


class StoreError(RunFailedError):
    """A run file could not be written; the run did not finish."""


class AgentUnavailableError(RunFailedError):
    """An agent or judge command did not run: it did not start or ran past its time."""

    def __init__(self, cause: str, *, role: str = "agent") -> None:
        super().__init__(f"the {role} command did not run: {cause}")
        self.role = role
        self.cause = cause

    def __reduce__(self) -> "tuple[partial[AgentUnavailableError], tuple[str]]":
        """Built again from its cause and role, so it can cross to another process."""
        return partial(type(self), role=self.role), (self.cause,)


class JudgeUnavailableError(AgentUnavailableError):
    """The judge of an attempt did not run; told apart from an error of the checks' port."""


class CallCancelledError(AiprError):
    """Raised by a port whose call the caller stopped: what asked is cancelled, it did not fail."""


class StepCancelledError(AiprError):
    """The caller asked to stop while a step was under way; the step did not fail."""

    def __init__(self, step: str, attempt_log: "list[JsonValue]") -> None:
        super().__init__(f"step {step} cancelled after {len(attempt_log)} attempts")
        self.step = step
        self.attempt_log = attempt_log


class StepFailedError(RunFailedError):
    """A step ran out of attempts or crashed."""

    def __init__(
        self,
        step: str,
        reason: str,
        attempt_log: "list[JsonValue] | None" = None,
        code: str = "server",
        details: "dict[str, JsonValue] | None" = None,
        attempts: int = 0,
    ) -> None:
        super().__init__(f"step {step} failed: {reason}")
        self.step = step
        self.reason = reason
        self.code = code
        self.details: dict[str, JsonValue] = details or {}
        self.attempt_log: list[JsonValue] = attempt_log or []
        self.attempts = attempts
        """How many times the step ran, for a failure that keeps no attempt log."""
