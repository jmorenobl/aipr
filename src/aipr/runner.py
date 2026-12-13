"""The runner: a plain loop over the state machine that writes the run file after every step."""

from collections.abc import Mapping
from dataclasses import dataclass

from aipr.errors import StepFailedError
from aipr.executors import Executor
from aipr.model import JsonObject, JsonValue, Procedure
from aipr.ports import RunStore


@dataclass(frozen=True)
class RunResult:
    """How a run ended."""

    run_id: str
    done: bool
    result: JsonObject
    failed_step: str = ""
    reason: str = ""


def _entry(step: str, kind: str, status: str, attempts: int) -> JsonValue:
    return {"step": step, "kind": kind, "status": status, "attempts": attempts}


def _record(run_id: str, done: bool, state: JsonObject, trace: list[JsonValue]) -> JsonObject:
    return {"run_id": run_id, "done": done, "state": state, "trace": trace}


def run_procedure(
    procedure: Procedure,
    inputs: JsonObject,
    executors: Mapping[str, Executor],
    store: RunStore,
    run_id: str,
) -> RunResult:
    """Walk the procedure from Start to End; a failed step ends the run with its reason."""
    state: JsonObject = dict(inputs)
    trace: list[JsonValue] = []
    name = procedure.steps[0].name
    while name:
        step = procedure.step(name)
        try:
            outcome = executors[step.kind](step, state)
        except StepFailedError as failure:
            trace.append(_entry(step.name, step.kind, "failed", 0))
            store.save(run_id, _record(run_id, False, state, trace))
            return RunResult(run_id, False, {}, failure.step, failure.reason)
        state.update(outcome.updates)
        entry = _entry(step.name, step.kind, "ok", outcome.attempts)
        if outcome.attempt_log and isinstance(entry, dict):
            entry["log"] = outcome.attempt_log
        trace.append(entry)
        store.save(run_id, _record(run_id, outcome.result is not None, state, trace))
        if outcome.result is not None:
            return RunResult(run_id, True, outcome.result)
        name = outcome.next_step
    return RunResult(run_id, False, {})
