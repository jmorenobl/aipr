"""The agent step: builds each prompt, asks the agent and has the gates decide its answer."""

import json
from collections.abc import Callable
from dataclasses import dataclass, field, replace

from aipr.errors import (
    AgentUnavailableError,
    CallCancelledError,
    JudgeUnavailableError,
    StepCancelledError,
    StepFailedError,
)
from aipr.execution.events import AttemptAccepted, AttemptRejected, NullObserver, RunObserver
from aipr.execution.executors import StepOutcome, kept_answers, no_clock, port_call, read_state
from aipr.execution.gates import (
    NamedGate,
    Rejection,
    checks_gate,
    judge_gate,
    run_gates,
    run_named_gates,
    shape_gates,
)
from aipr.jsonio import as_cost, as_count, parse_agent_answer
from aipr.model import Config, Field, JsonObject, JsonValue, LoopPass, Step, StepConfig, StepContext
from aipr.ports import (
    AgentPort,
    AgentReply,
    AgentRequest,
    Cancellation,
    Reference,
    ScriptPort,
    Usage,
    loop_positions,
)
from aipr.templates import fill_paths


def _loop_lines(loop_pass: LoopPass | None) -> list[str]:
    if loop_pass is None:
        return []
    lines: list[str] = []
    for each in loop_pass.nest:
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
    return AgentRequest(
        prompt="",
        run_id=context.run_id,
        step=step.name,
        attempt=0,
        passes=loop_positions(context.loop_pass.nest if context.loop_pass is not None else ()),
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


def attempt_entry(
    answer: JsonValue,
    refusal: Rejection | AgentUnavailableError | CallCancelledError | None,
    usage: Usage | None = None,
    judge: "AttemptJudge | None" = None,
) -> JsonObject:
    """One entry of the attempt log; a call that was not measured has no usage key.

    Only a gate that rejected is named: an agent that did not answer, or a call that
    the caller stopped, rejected nothing.
    """
    entry: JsonObject = {"answer": answer, "rejection": None}
    if isinstance(refusal, Rejection):
        entry["rejection"] = refusal.reason
        entry["gate"] = refusal.gate
    elif isinstance(refusal, CallCancelledError):
        entry["rejection"] = "the caller stopped the call"
    elif refusal is not None:
        entry["rejection"] = str(refusal)
    judge_usage = None if judge is None else judge.usage
    return entry | _measured("usage", usage) | _measured("judge_usage", judge_usage)


def _unanswered(step: Step, error: AgentUnavailableError, log: list[JsonValue]) -> StepFailedError:
    """The failure of a step whose agent or judge did not run."""
    return StepFailedError(step.name, str(error), log, code="server")


def _undecided(
    step: Step, error: JudgeUnavailableError | CallCancelledError, log: list[JsonValue]
) -> StepFailedError | StepCancelledError:
    """How a step ends whose gates could not decide: cancelled only if the caller stopped them."""
    if isinstance(error, CallCancelledError):
        return StepCancelledError(step.name, log)
    return _unanswered(step, error, log)


@dataclass
class AttemptJudge:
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
        self, settings: StepConfig, attempt_judge: AttemptJudge | None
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
        mistyped = run_gates(shape_gates(step.produces), reads, answer)
        if mistyped is not None:
            return {}, Rejection("type", mistyped)
        kept = kept_answers(step, answer)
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

    def _ask(
        self, step: Step, asked: AgentRequest, log: list[JsonValue]
    ) -> tuple[AgentReply, float]:
        """The agent's reply and the seconds it took; an agent that is not there fails the step.

        A question the caller stopped is no attempt: nothing was answered.
        """
        asked_at = self.monotonic()
        try:
            with port_call(step, log):
                reply = self.agent.ask(asked)
        except AgentUnavailableError as error:
            log.append(attempt_entry(None, error))
            raise _unanswered(step, error, log) from error
        return reply, self.monotonic() - asked_at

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
            attempt_judge = AttemptJudge(judge, asked) if judge is not None else None
            gates = self._answer_gates(settings, attempt_judge)
            reply, took = self._ask(step, asked, log)
            waited += took
            answer = parse_agent_answer(reply.text)
            try:
                kept, rejection = self._judged(step, reads, answer, gates)
            except (JudgeUnavailableError, CallCancelledError) as error:
                log.append(attempt_entry(answer, error, reply.usage, attempt_judge))
                raise _undecided(step, error, log) from error
            answered = reply.text if answer is None else answer
            log.append(attempt_entry(answered, rejection, reply.usage, attempt_judge))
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
