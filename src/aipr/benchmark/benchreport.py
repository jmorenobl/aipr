"""What a bench measured, as data, as a JSON object and as text."""

import statistics
from collections.abc import Sequence
from dataclasses import dataclass

from aipr.model import JsonObject, JsonValue


@dataclass(frozen=True)
class RunUsage:
    """The tokens, cost and turns of the agent calls of one run."""

    input_tokens: int = 0
    output_tokens: int = 0
    cache_read_input_tokens: int = 0
    cache_creation_input_tokens: int = 0
    cost_usd: float = 0.0
    turns: int = 0

    def plus(self, other: "RunUsage") -> "RunUsage":
        return RunUsage(
            self.input_tokens + other.input_tokens,
            self.output_tokens + other.output_tokens,
            self.cache_read_input_tokens + other.cache_read_input_tokens,
            self.cache_creation_input_tokens + other.cache_creation_input_tokens,
            self.cost_usd + other.cost_usd,
            self.turns + other.turns,
        )

    @property
    def tokens_in(self) -> int:
        return self.input_tokens + self.cache_read_input_tokens + self.cache_creation_input_tokens


@dataclass(frozen=True)
class RunReport:
    """One run of one arm."""

    ok: bool
    reason: str | None
    started_at: float
    seconds: float
    agent_calls: int
    usage: RunUsage | None
    result: JsonObject | None
    decisions: int | None = None
    run_id: str | None = None
    answer: str | None = None

    def to_json(self) -> JsonObject:
        usage = self.usage
        report: JsonObject = {
            "ok": self.ok,
            "reason": self.reason,
            "started_at": self.started_at,
            "seconds": self.seconds,
            "agent_calls": self.agent_calls,
            "input_tokens": usage.input_tokens if usage else None,
            "output_tokens": usage.output_tokens if usage else None,
            "cache_read_input_tokens": usage.cache_read_input_tokens if usage else None,
            "cache_creation_input_tokens": usage.cache_creation_input_tokens if usage else None,
            "cost_usd": usage.cost_usd if usage else None,
            "turns": usage.turns if usage else None,
            "result": self.result,
        }
        optional: JsonObject = {
            "decisions": self.decisions,
            "run_id": self.run_id,
            "answer": self.answer,
        }
        return report | {key: value for key, value in optional.items() if value is not None}


def _mean(values: Sequence[float]) -> float | None:
    return statistics.mean(values) if values else None


@dataclass(frozen=True)
class ArmReport:
    """The runs of one arm and their summary."""

    name: str
    runs: tuple[RunReport, ...]

    @property
    def succeeded(self) -> int:
        return sum(1 for run in self.runs if run.ok)

    @property
    def seconds_median(self) -> float:
        return float(statistics.median(run.seconds for run in self.runs))

    @property
    def seconds_mean(self) -> float:
        return float(statistics.mean(run.seconds for run in self.runs))

    @property
    def agent_calls_mean(self) -> float:
        return float(statistics.mean(run.agent_calls for run in self.runs))

    @property
    def measured(self) -> tuple[RunUsage, ...]:
        return tuple(run.usage for run in self.runs if run.usage is not None)

    @property
    def tokens_in_mean(self) -> float | None:
        return _mean([usage.tokens_in for usage in self.measured])

    @property
    def tokens_out_mean(self) -> float | None:
        return _mean([usage.output_tokens for usage in self.measured])

    @property
    def cost_usd_mean(self) -> float | None:
        return _mean([usage.cost_usd for usage in self.measured])

    @property
    def decisions_mean(self) -> float | None:
        return _mean([run.decisions for run in self.runs if run.decisions is not None])

    def to_json(self) -> JsonObject:
        report: JsonObject = {
            "succeeded": self.succeeded,
            "seconds_median": self.seconds_median,
            "seconds_mean": self.seconds_mean,
            "agent_calls_mean": self.agent_calls_mean,
            "measured_runs": len(self.measured),
            "tokens_in_mean": self.tokens_in_mean,
            "tokens_out_mean": self.tokens_out_mean,
            "cost_usd_mean": self.cost_usd_mean,
        }
        if self.decisions_mean is not None:
            report["decisions_mean"] = self.decisions_mean
        report["runs"] = [run.to_json() for run in self.runs]
        return report

    def summary_line(self) -> str:
        decisions = self.decisions_mean
        calls = f"{self.agent_calls_mean:.1f} agent calls"
        if decisions is not None:
            calls += f", {decisions:.1f} decisions"
        total = len(self.runs)
        measured = len(self.measured)
        line = (
            f"{self.name}: {self.succeeded}/{total} succeeded, time median "
            f"{self.seconds_median:.1f}s mean {self.seconds_mean:.1f}s, per run: {calls}, "
        )
        tokens_in, tokens_out, cost = self.tokens_in_mean, self.tokens_out_mean, self.cost_usd_mean
        if tokens_in is None or tokens_out is None or cost is None:
            return line + "tokens n/a, cost n/a"
        line += f"tokens in {round(tokens_in)} out {round(tokens_out)}, cost ${cost:.4f}"
        return line + (f" (measured in {measured} of {total} runs)" if measured < total else "")

    def failure_lines(self) -> list[str]:
        return [
            f"{self.name} run {number} failed: {run.reason}"
            for number, run in enumerate(self.runs, 1)
            if not run.ok
        ]


@dataclass(frozen=True)
class BenchReport:
    """The whole bench: both arms over the same number of runs."""

    procedure: str
    repeat: int
    check: str | None
    aipr: ArmReport
    skill: ArmReport

    def to_json(self) -> JsonObject:
        arms: dict[str, JsonValue] = {"aipr": self.aipr.to_json(), "skill": self.skill.to_json()}
        return {
            "procedure": self.procedure,
            "repeat": self.repeat,
            "check": self.check,
            "arms": arms,
        }

    def to_text(self) -> str:
        checked = f"checked by {self.check}" if self.check else "not checked"
        arms = (self.aipr, self.skill)
        lines = [f"bench {self.procedure}: repeat {self.repeat}, {checked}"]
        lines += [arm.summary_line() for arm in arms]
        lines += [line for arm in arms for line in arm.failure_lines()]
        return "\n".join(lines)
