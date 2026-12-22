"""Wrappers that count the calls an agent command and the decision model receive."""

from dataclasses import dataclass, field

from aipr.errors import AiprError
from aipr.model import JsonObject
from aipr.ports import DecisionPort, HttpReply, PromptPort


@dataclass
class CallLog:
    """What one run asked of the outside: each agent output (None if it did not run)."""

    outputs: list[str | None] = field(default_factory=list)
    decisions: int = 0


@dataclass(frozen=True)
class CountingAgent:
    """Passes each prompt to the wrapped agent and records what came back."""

    inner: PromptPort
    log: CallLog

    def ask(self, prompt: str) -> str:
        try:
            output = self.inner.ask(prompt)
        except AiprError:
            self.log.outputs.append(None)
            raise
        self.log.outputs.append(output)
        return output


@dataclass(frozen=True)
class CountingDecisions:
    """Passes each request to the decision model and counts it."""

    inner: DecisionPort
    log: CallLog

    def post(self, url: str, body: JsonObject) -> HttpReply:
        self.log.decisions += 1
        return self.inner.post(url, body)
