"""The bench: runs each arm the same number of times, alternating, and measures every run."""

from collections.abc import Callable, Sequence
from dataclasses import dataclass

from aipr.benchreport import ArmReport, BenchReport, RunReport, Usage
from aipr.jsonio import parse_object
from aipr.model import JsonObject
from aipr.ports import ScriptResult


@dataclass(frozen=True)
class ArmRun:
    """What one execution of an arm produced: the outcome and the raw output of each agent call."""

    completed: bool
    reason: str
    result: JsonObject | None
    outputs: tuple[str | None, ...]
    run_id: str | None = None
    answer: str | None = None
    decisions: int | None = None


type ArmExecutor = Callable[[], ArmRun]
type Check = Callable[[JsonObject], str | None]


def _whole(usage: JsonObject, key: str) -> int:
    value = usage.get(key)
    return value if isinstance(value, int) and not isinstance(value, bool) else 0


def measure(output: str | None) -> Usage | None:
    """The usage of one call if its output is a claude -p envelope that reports it."""
    envelope = parse_object(output) if output is not None else None
    if envelope is None or envelope.get("type") != "result":
        return None
    usage = envelope.get("usage")
    cost = envelope.get("total_cost_usd")
    turns = envelope.get("num_turns")
    if (
        not isinstance(usage, dict)
        or isinstance(cost, bool)
        or not isinstance(cost, int | float)
        or isinstance(turns, bool)
        or not isinstance(turns, int)
    ):
        return None
    return Usage(
        _whole(usage, "input_tokens"),
        _whole(usage, "output_tokens"),
        _whole(usage, "cache_read_input_tokens"),
        _whole(usage, "cache_creation_input_tokens"),
        float(cost),
        turns,
    )


def total_usage(outputs: Sequence[str | None]) -> Usage | None:
    """The sum over every call, or None when any call is not measured."""
    total = Usage()
    for output in outputs:
        usage = measure(output)
        if usage is None:
            return None
        total = total.plus(usage)
    return total


def check_reason(result: ScriptResult) -> str | None:
    """None when the check script exited 0, else why it rejected the run."""
    if result.ok:
        return None
    printed = result.output.strip()
    return f"check: {printed}" if printed else f"check: exit code {result.exit_code}"


def _report(run: ArmRun, started_at: float, seconds: float, check: Check | None) -> RunReport:
    reason: str | None = None if run.completed else run.reason
    if run.completed and run.result is not None and check is not None:
        reason = check(run.result)
    return RunReport(
        ok=reason is None,
        reason=reason,
        started_at=started_at,
        seconds=seconds,
        agent_calls=len(run.outputs),
        usage=total_usage(run.outputs),
        result=run.result if run.completed else None,
        decisions=run.decisions,
        run_id=run.run_id,
        answer=run.answer,
    )


def run_bench(
    procedure: str,
    repeat: int,
    check_path: str | None,
    arms: tuple[ArmExecutor, ArmExecutor],
    clock: Callable[[], float],
    check: Check | None,
) -> BenchReport:
    """Run aipr 1, skill 1, aipr 2, skill 2…; `arms` is (aipr, skill)."""
    begin = clock()
    runs: tuple[list[RunReport], list[RunReport]] = ([], [])
    for _ in range(repeat):
        for execute, reports in zip(arms, runs, strict=True):
            start = clock()
            run = execute()
            seconds = clock() - start
            reports.append(_report(run, start - begin, seconds, check))
    return BenchReport(
        procedure,
        repeat,
        check_path,
        ArmReport("aipr", tuple(runs[0])),
        ArmReport("skill", tuple(runs[1])),
    )
