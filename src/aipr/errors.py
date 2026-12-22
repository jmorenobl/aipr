"""The aipr exception hierarchy; only the CLI turns these into messages and exit codes."""

from dataclasses import dataclass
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


class ProcedureError(AiprError):
    """The procedure folder is not valid (exit code 1)."""

    @property
    def diagnostics(self) -> tuple[Diagnostic, ...]:
        """What is wrong with the folder, as data."""
        raise NotImplementedError


def diagnostic_text(line: int, problem: str) -> str:
    """The text of an error at a line of procedure.aip; `problem` is `<code>: <message>`."""
    return f"procedure.aip:{line}: error {problem}"


def diagnostic(line: int, problem: str) -> ProcedureError:
    """A ProcedureError at a line of procedure.aip; `problem` is `<code>: <message>`."""
    return ProcedureError(diagnostic_text(line, problem))


def folder_diagnostic(problem: str) -> ProcedureError:
    """A ProcedureError about the procedure folder as a whole, with no line to point at."""
    return ProcedureError(f"error {problem}")


def config_diagnostic(problem: str) -> ProcedureError:
    """A ProcedureError about aipr.toml; `problem` is `<code>: <message>`."""
    return ProcedureError(f"aipr.toml: error {problem}")


class UsageError(AiprError):
    """The command line or the inputs are not valid (exit code 3)."""


class RunFailedError(AiprError):
    """Base class of the errors that stop a run or a make that had started (exit code 2)."""


class MakeFailedError(RunFailedError):
    """The agent never produced a valid procedure; the message holds every attempt."""


class StoreError(RunFailedError):
    """A run file could not be written; the run did not finish."""


class AgentUnavailableError(RunFailedError):
    """An agent or judge command did not run: it did not start or ran past its time."""

    def __init__(self, role: str, cause: str) -> None:
        super().__init__(f"the {role} command did not run: {cause}")
        self.role = role
        self.cause = cause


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
