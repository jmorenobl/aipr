"""Step executors, chosen from a registry keyed by step kind."""

import json
from collections.abc import Container, Iterable, Iterator, Mapping
from contextlib import contextmanager
from dataclasses import dataclass, field
from typing import Protocol

from aipr.errors import CallCancelledError, StepCancelledError, StepFailedError, UsageError
from aipr.execution.aggregate import fold, resolve
from aipr.execution.gates import run_gates, script_shape_gates, shape_gates
from aipr.execution.requirements import unmet
from aipr.jsonio import answer_value, as_number, parse_kept_object
from aipr.model import ANSWER_TYPES, JsonObject, JsonValue, KindName, Step, StepContext
from aipr.ports import ScriptPort, ScriptResult, exit_reason


@dataclass(frozen=True)
class StepOutcome:
    """What a step added to the state and where the run goes next."""

    updates: JsonObject = field(default_factory=dict)
    next_step: str = ""
    attempts: int = 1
    result: JsonObject | None = None
    attempt_log: list[JsonValue] = field(default_factory=list)
    extra: JsonObject = field(default_factory=dict)
    """Further keys for the step's trace entry."""


def no_clock() -> float:
    """The clock of a run nobody times: it never moves."""
    return 0.0


@contextmanager
def port_call(step: Step, attempt_log: list[JsonValue] | None = None) -> Iterator[None]:
    """A call of a port that the caller may stop: the step is then cancelled, and did not fail."""
    try:
        yield
    except CallCancelledError as stopped:
        raise StepCancelledError(step.name, attempt_log or []) from stopped


class Executor(Protocol):
    """Runs one step; the third argument says where in the run the step is."""

    def __call__(
        self, step: Step, state: JsonObject, context: StepContext | None = None, /
    ) -> StepOutcome: ...


def _refuse_inputs_outside(fault: str, names: Iterable[str], allowed: Container[str]) -> None:
    """Refuse the inputs among `names` that are not in `allowed`, in the order of `names`."""
    outside = [name for name in names if name not in allowed]
    if outside:
        raise UsageError(f"{fault} input: {', '.join(outside)}")


def refuse_missing_inputs(start: Step, inputs: Container[str]) -> None:
    """Refuse a run whose inputs lack a key the Start step declares."""
    _refuse_inputs_outside("missing", [item.name for item in start.produces], inputs)


def refuse_bad_inputs(start: Step, inputs: JsonObject) -> None:
    """Refuse a run with a missing, undeclared or mistyped input."""
    refuse_missing_inputs(start, inputs)
    _refuse_inputs_outside("unknown", inputs, [item.name for item in start.produces])
    rejection = run_gates(shape_gates(start.produces), {}, inputs)
    if rejection:
        raise UsageError(f"invalid input: {rejection}")


def execute_start(
    step: Step, state: JsonObject, _context: StepContext | None = None
) -> StepOutcome:
    """Refuse bad inputs; keep answer inputs as answer objects."""
    refuse_bad_inputs(step, state)
    answers = {
        item.name: _answer_object(state[item.name])
        for item in step.produces
        if item.type in ANSWER_TYPES
    }
    return StepOutcome(answers, step.next_step)


def execute_end(step: Step, state: JsonObject, _context: StepContext | None = None) -> StepOutcome:
    """Close the run with the keys the End step reads."""
    return StepOutcome(result=read_state(step, state))


def read_state(step: Step, state: JsonObject) -> JsonObject:
    """The part of the state the step reads."""
    return {key: state[key] for key in step.reads if key in state}


def _answer_object(value: JsonValue) -> JsonValue:
    """A plain value as an answer object; an object is kept as it is."""
    return value if isinstance(value, dict) else {"value": value}


def kept_answers(step: Step, printed: JsonObject) -> JsonObject:
    """The produced keys of an output, each choice or true_or_false as an answer object."""
    return {
        item.name: _answer_object(printed[item.name])
        if item.type in ANSWER_TYPES
        else printed[item.name]
        for item in step.produces
    }


@dataclass(frozen=True)
class _ConfidenceCheck:
    """The result of a Route's Confidence_Below against one answer."""

    fired: bool
    entry: JsonObject


def _confidence_check(step: Step, answer: JsonValue) -> _ConfidenceCheck | None:
    """None for a Route without Confidence_Below; absent or low confidence fires it."""
    bar = step.confidence_below
    if bar is None:
        return None
    raw = answer.get("confidence") if isinstance(answer, dict) else None
    confidence = as_number(raw)
    fired = confidence is None or confidence < bar
    entry: JsonObject = {"below": bar, "confidence": confidence, "fired": fired}
    if fired:
        entry["reason"] = "absent" if confidence is None else "below"
    return _ConfidenceCheck(fired, entry)


def execute_route(
    step: Step, state: JsonObject, _context: StepContext | None = None
) -> StepOutcome:
    """Follow the branch whose label equals the value of the key the step reads."""
    for key in step.reads:
        fired = _confidence_check(step, state.get(key))
        if fired is not None and fired.fired:
            return StepOutcome(
                next_step=step.confidence_target,
                extra={"check": fired.entry, "value": None, "to": step.confidence_target},
            )
        value = answer_value(state.get(key))
        label = json.dumps(value) if isinstance(value, bool) else str(value)
        for branch_label, target in step.branches:
            if branch_label == label:
                extra: JsonObject = {"value": label, "to": target}
                if fired:
                    extra["check"] = fired.entry
                return StepOutcome(next_step=target, extra=extra)
    raise StepFailedError(
        step.name,
        f"no branch matches {[state.get(k) for k in step.reads]}",
        code="no_branch",
    )


def _ran_and_failed(
    step: Step, reason: str, code: str, details: JsonObject | None = None
) -> StepFailedError:
    """The failure of a step whose script ran: it is not retried, so it ran once."""
    return StepFailedError(step.name, reason, code=code, details=details, attempts=1)


def _timed_out(step: Step, seconds: float) -> StepFailedError:
    """The failure of a script stopped for running past its time, whatever it had printed."""
    return _ran_and_failed(
        step,
        f"{step.script} did not finish in {seconds:g} seconds",
        "timeout",
        {"script": step.script, "seconds": seconds},
    )


def _script_failed_reason(script: str, result: ScriptResult) -> str:
    """Why a script printed no usable object; -1 is the adapter's code for no exit at all,
    with the cause in the output."""
    if result.exit_code == -1:
        return result.output
    if result.exit_code == 0:
        return f"{script} did not print a JSON object"
    return exit_reason(script, result.exit_code, result.stderr)


@dataclass(frozen=True)
class ScriptExecutor:
    """Runs the step script with the keys it reads and keeps what it prints."""

    scripts: ScriptPort
    requires: tuple[tuple[str, str], ...] = ()

    def _check_requires(self, step: Step) -> None:
        if not self.requires:
            return
        with port_call(step):
            version = self.scripts.interpreter_version()
        lacking = unmet(self.requires, version)
        if lacking:
            raise StepFailedError(
                step.name,
                "requires_unmet: this machine lacks what the procedure requires: "
                + "; ".join(lacking),
                code="requires_unmet",
            )

    def _validated(self, step: Step, state: JsonObject, printed: JsonObject) -> JsonObject:
        missing = [item.name for item in step.produces if item.name not in printed]
        if missing:
            reason = f"{step.script} did not produce: {', '.join(missing)}"
            raise _ran_and_failed(step, reason, "invalid_output")
        kept = kept_answers(step, printed)
        rejection = run_gates(script_shape_gates(step.produces), state, kept)
        if rejection:
            raise _ran_and_failed(step, rejection, "invalid_output")
        return kept

    def __call__(
        self, step: Step, state: JsonObject, _context: StepContext | None = None
    ) -> StepOutcome:
        self._check_requires(step)
        payload: JsonObject = {
            "state": read_state(step, state),
            "assets": dict(step.assets),
            "expects": {item.name: item.type for item in step.produces},
        }
        with port_call(step):
            result = self.scripts.run(step.script, payload, step.arguments)
        if result.timed_out is not None:
            raise _timed_out(step, result.timed_out)
        printed = parse_kept_object(result.output) if result.ok else None
        if printed is None:
            raise _ran_and_failed(
                step,
                _script_failed_reason(step.script, result),
                "script_failed",
                {"script": step.script, "exit_code": result.exit_code, "stderr": result.stderr},
            )
        kept = self._validated(step, state, printed)
        extra: JsonObject = {"script": step.script, "stdin": payload}
        if step.command:
            extra["command"] = list(step.command)
        return StepOutcome(kept, step.next_step, extra=extra)


def execute_aggregate(
    step: Step, state: JsonObject, _context: StepContext | None = None
) -> StepOutcome:
    """Fold each aggregation over its source and write one flat boolean per aggregation."""
    resolutions: dict[str, JsonValue] = {}
    summary: JsonObject = {}
    for aggregation in step.aggregations:
        resolved = resolve(aggregation, state)
        resolutions[aggregation.name] = list[JsonValue](resolved)
        summary[aggregation.name] = {"value": fold(aggregation.mode, resolved)}
    return StepOutcome(
        {step.produces[0].name: summary},
        step.next_step,
        extra={"resolutions": resolutions},
    )


def build_registry(
    agent: Executor, script: Executor, decide: Executor | None = None
) -> Mapping[KindName, Executor]:
    """The strategy table the runner dispatches on.

    The executors that need collaborators come in already built, so the composition root
    builds each one once, with everything it needs (judges, Requires, the clock).
    """
    registry: dict[KindName, Executor] = {
        "start": execute_start,
        "agent": agent,
        "route": execute_route,
        "script": script,
        "aggregate": execute_aggregate,
        "end": execute_end,
    }
    if decide is not None:
        registry["decide"] = decide
    return registry
