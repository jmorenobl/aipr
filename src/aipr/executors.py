"""Step executors, chosen from a registry keyed by step kind."""

import json
from collections.abc import Callable, Container, Iterable, Mapping
from dataclasses import dataclass, field, replace
from typing import Protocol

from aipr.aggregate import fold, resolve
from aipr.errors import (
    AgentUnavailableError,
    JudgeUnavailableError,
    StepCancelledError,
    StepFailedError,
    UsageError,
)
from aipr.events import AttemptAccepted, AttemptRejected, NullObserver, RunObserver
from aipr.gates import (
    NamedGate,
    Rejection,
    checks_gate,
    judge_gate,
    run_gates,
    run_named_gates,
    script_shape_gates,
    shape_gates,
    type_gates,
)
from aipr.jsonio import (
    answer_value,
    as_cost,
    as_count,
    as_number,
    parse_agent_answer,
    parse_kept_object,
)
from aipr.model import (
    ANSWER_TYPES,
    Config,
    Field,
    JsonObject,
    JsonValue,
    LoopPass,
    Step,
    StepConfig,
    StepContext,
)
from aipr.ports import (
    AgentPort,
    AgentRequest,
    Cancellation,
    LoopPosition,
    Reference,
    ScriptPort,
    ScriptResult,
    Usage,
    exit_reason,
)
from aipr.requirements import unmet
from aipr.templates import fill_paths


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


def _loop_lines(loop_pass: LoopPass | None) -> list[str]:
    if loop_pass is None:
        return []
    lines: list[str] = []
    for each in (*loop_pass.enclosing, loop_pass):
        lines.append(f"{each.word} {each.loop}: pass {each.number} of {each.at_most}")
        if each.number == each.at_most and each.word == "Loop":
            lines.append("This is the last pass: no pass follows it.")
    return lines


def render_instruction(step: Step, state: JsonObject) -> str:
    """The step's own text with `{key}` and `{assets[name]}` filled in, no aipr lines."""
    return fill_paths(step.instruction, state, dict(step.assets))


def as_written(path: str) -> str:
    """The location of a resource for a caller that knows no procedure folder."""
    return path


def _reference_lines(step: Step, locate: Callable[[str], str]) -> list[str]:
    """One line per reference of the step: the agent opens the file itself, if it needs it."""
    if not step.references:
        return []
    return [
        "References, files to read only if the task calls for them:",
        *(
            f"- {locate(path)}: {text}" if text else f"- {locate(path)}"
            for path, text in step.references
        ),
    ]


def key_line(field: Field) -> str:
    """How a prompt lists a key to answer: its name, its type and any labels."""
    labels = f" one of {list(field.labels)}" if field.labels else ""
    return f"- {field.name}: {field.type}{labels}"


def build_prompt(
    step: Step,
    state: JsonObject,
    rejection: str | None,
    loop_pass: LoopPass | None = None,
    locate: Callable[[str], str] = as_written,
) -> str:
    """The prompt for one attempt; a rejection reason is added from the second attempt on."""
    reads = read_state(step, state)
    instruction = render_instruction(step, state)
    lines = [f"Step: {step.name}", *_loop_lines(loop_pass), instruction]
    lines.append(f"State: {json.dumps(reads, sort_keys=True)}")
    lines.extend(_reference_lines(step, locate))
    lines.append("Answer with one JSON object with these keys:")
    lines.extend(f"{key_line(item)} {item.description}".rstrip() for item in step.produces)
    if rejection:
        lines.append(f"Your previous answer was rejected: {rejection}")
    return "\n".join(lines)


def _request(step: Step, context: StepContext) -> AgentRequest:
    """What every attempt of the step asks with, but for the prompt and the attempt number."""
    inner = context.loop_pass
    passes = (*inner.enclosing, inner) if inner is not None else ()
    return AgentRequest(
        prompt="",
        run_id=context.run_id,
        step=step.name,
        attempt=0,
        passes=tuple(LoopPosition(loop=each.loop, number=each.number) for each in passes),
        references=tuple(Reference(path=path, description=text) for path, text in step.references),
    )


def usage_json(usage: Usage) -> JsonObject:
    """The five keys the run file keeps for one call; each is null when not known or no amount."""
    return {
        "input_tokens": as_count(usage.input_tokens),
        "output_tokens": as_count(usage.output_tokens),
        "cache_read_input_tokens": as_count(usage.cache_read_input_tokens),
        "cache_creation_input_tokens": as_count(usage.cache_creation_input_tokens),
        "cost_usd": as_cost(usage.cost_usd),
    }


def _measured(key: str, usage: Usage | None) -> JsonObject:
    """The usage of a call under `key`; no key at all when the call says nothing it used."""
    kept: JsonObject = {} if usage is None else usage_json(usage)
    return {key: kept} if any(amount is not None for amount in kept.values()) else {}


def _attempt_entry(
    answer: JsonValue,
    rejection: Rejection | None,
    usage: Usage | None,
    judge: "_AttemptJudge | None",
    unanswered: AgentUnavailableError | None = None,
) -> JsonObject:
    """One entry of the attempt log; a call that was not measured has no usage key.

    Only a gate that rejected is named: an agent that did not answer rejected nothing.
    """
    entry: JsonObject = {"answer": answer, "rejection": None}
    if rejection is not None:
        entry["rejection"] = rejection.reason
        entry["gate"] = rejection.gate
    if unanswered is not None:
        entry["rejection"] = str(unanswered)
    judge_usage = None if judge is None else judge.usage
    return entry | _measured("usage", usage) | _measured("judge_usage", judge_usage)


def _unanswered(step: Step, error: AgentUnavailableError, log: list[JsonValue]) -> StepFailedError:
    """The failure of a step whose agent or judge did not run."""
    return StepFailedError(step.name, str(error), log, code="server")


@dataclass
class _AttemptJudge:
    """The judge of one attempt: its prompts go out as questions about that attempt, and
    what its call used is kept for the attempt's log."""

    judge: AgentPort
    asked: AgentRequest
    usage: Usage | None = None

    def ask(self, prompt: str) -> str:
        request = replace(self.asked, prompt=prompt, role="judge", references=())
        reply = self.judge.ask(request)
        self.usage = reply.usage
        return reply.text


@dataclass(frozen=True)
class AgentExecutor:
    """Asks the agent until its answer passes every gate or the attempts run out."""

    agent: AgentPort
    scripts: ScriptPort
    config: Config
    default_attempts: int
    judges: Callable[[str], AgentPort] | None = None
    agent_name: str = ""
    monotonic: Callable[[], float] = no_clock
    locate: Callable[[str], str] = as_written
    observer: RunObserver = field(default_factory=NullObserver)
    cancellation: Cancellation | None = None

    def _stop_before_retry(self, step: Step, attempt: int, log: list[JsonValue]) -> None:
        """Cancel the step between two attempts, keeping the attempts already made."""
        if attempt > 1 and self.cancellation is not None and self.cancellation.requested():
            raise StepCancelledError(step.name, log)

    def _judge(self, settings: StepConfig) -> AgentPort | None:
        """The judge of a step that configures one, when a judge can be built."""
        return self.judges(settings.judge) if settings.judge and self.judges else None

    def _answer_gates(
        self, settings: StepConfig, attempt_judge: _AttemptJudge | None
    ) -> list[NamedGate]:
        """The checks, then the judge if there is one."""
        gates: list[NamedGate] = [("check", checks_gate(self.scripts, settings.checks))]
        if attempt_judge is not None:
            gates.append(("judge", judge_gate(attempt_judge, settings.criteria)))
        return gates

    def _announce(self, asked: AgentRequest, rejection: Rejection | None) -> None:
        """Tell the observer how the gates decided the attempt."""
        if rejection is None:
            self.observer.notify(
                AttemptAccepted(
                    run_id=asked.run_id,
                    step=asked.step,
                    attempt=asked.attempt,
                    passes=asked.passes,
                )
            )
            return
        self.observer.notify(
            AttemptRejected(
                run_id=asked.run_id,
                step=asked.step,
                attempt=asked.attempt,
                gate=rejection.gate,
                reason=rejection.reason,
                passes=asked.passes,
            )
        )

    @staticmethod
    def _judged(
        step: Step,
        reads: JsonObject,
        answer: JsonObject | None,
        gates: list[NamedGate],
    ) -> tuple[JsonObject, Rejection | None]:
        """The answers to keep and the first gate that rejects the answer: type, then the rest."""
        if answer is None:
            return {}, Rejection("type", "the answer is not a JSON object")
        rejection = run_named_gates(type_gates(step.produces), reads, answer)
        if rejection is not None:
            return {}, rejection
        kept = _kept_answers(step, answer)
        return kept, run_named_gates(gates, reads, {**answer, **kept})

    def _accepted(
        self,
        step: Step,
        state: JsonObject,
        kept: JsonObject,
        attempt: int,
        log: list[JsonValue],
        waited: float,
    ) -> StepOutcome:
        """The outcome of the attempt whose answer every gate let through."""
        references: list[JsonValue] = [
            {"path": path, "description": text} for path, text in step.references
        ]
        return StepOutcome(
            kept,
            step.next_step,
            attempt,
            attempt_log=log,
            extra={
                "answered_by": {"agent": self.agent_name, "session": None},
                "prompt": render_instruction(step, state),
                "references": references,
                "waited_seconds": round(waited, 3),
            },
        )

    def __call__(
        self, step: Step, state: JsonObject, context: StepContext | None = None
    ) -> StepOutcome:
        context = context or StepContext()
        settings = self.config.for_step(step.name)
        judge = self._judge(settings)
        request = _request(step, context)
        limit = self.default_attempts if settings.max_attempts is None else settings.max_attempts
        reads = read_state(step, state)
        rejection: Rejection | None = None
        log: list[JsonValue] = []
        waited = 0.0
        for attempt in range(1, limit + 1):
            self._stop_before_retry(step, attempt, log)
            reason = None if rejection is None else rejection.reason
            prompt = build_prompt(step, state, reason, context.loop_pass, self.locate)
            asked = replace(request, prompt=prompt, attempt=attempt)
            attempt_judge = _AttemptJudge(judge, asked) if judge is not None else None
            gates = self._answer_gates(settings, attempt_judge)
            asked_at = self.monotonic()
            try:
                reply = self.agent.ask(asked)
            except AgentUnavailableError as error:
                log.append(_attempt_entry(None, None, None, None, error))
                raise _unanswered(step, error, log) from error
            waited += self.monotonic() - asked_at
            answer = parse_agent_answer(reply.text)
            try:
                kept, rejection = self._judged(step, reads, answer, gates)
            except JudgeUnavailableError as error:
                log.append(_attempt_entry(answer, None, reply.usage, attempt_judge, error))
                raise _unanswered(step, error, log) from error
            answered = reply.text if answer is None else answer
            log.append(_attempt_entry(answered, rejection, reply.usage, attempt_judge))
            self._announce(asked, rejection)
            if rejection is None:
                return self._accepted(step, state, kept, attempt, log, waited)
        last = "" if rejection is None else rejection.reason
        raise StepFailedError(
            step.name,
            f"rejected after {limit} attempts: {last}",
            log,
            code="invalid_output",
        )


def _answer_object(value: JsonValue) -> JsonValue:
    """A plain value as an answer object; an object is kept as it is."""
    return value if isinstance(value, dict) else {"value": value}


def _kept_answers(step: Step, printed: JsonObject) -> JsonObject:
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
        lacking = unmet(self.requires, self.scripts.interpreter_version()) if self.requires else []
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
        kept = _kept_answers(step, printed)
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
        result = self.scripts.run(step.script, payload, step.command[2:])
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
) -> Mapping[str, Executor]:
    """The strategy table the runner dispatches on.

    The executors that need collaborators come in already built, so the composition root
    builds each one once, with everything it needs (judges, Requires, the clock).
    """
    registry: dict[str, Executor] = {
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
