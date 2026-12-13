"""The aipr exception hierarchy; only the CLI turns these into messages and exit codes."""


class AiprError(Exception):
    """Base class of every error aipr raises on purpose."""


class ProcedureError(AiprError):
    """The procedure folder is not valid (exit code 1)."""


class UsageError(AiprError):
    """The command line or the inputs are not valid (exit code 3)."""


class MakeFailedError(AiprError):
    """The agent never produced a valid procedure; the message holds every attempt."""


class StepFailedError(AiprError):
    """A step ran out of attempts or crashed (exit code 2)."""

    def __init__(self, step: str, reason: str) -> None:
        super().__init__(f"step {step} failed: {reason}")
        self.step = step
        self.reason = reason
