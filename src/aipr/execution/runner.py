"""The runner: a plain loop over the state machine that writes the run file after every step."""

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field, replace
from typing import Literal

from aipr.errors import StepCancelledError, StepFailedError, UsageError
from aipr.execution.aggregate import resolve_answer
from aipr.execution.events import (
    AttemptAccepted,
    NullObserver,
    RunFinished,
    RunObserver,
    StepFinished,
    StepStarted,
)
from aipr.execution.executors import Executor, StepOutcome, no_clock, read_state, refuse_bad_inputs
from aipr.execution.history import run_history
from aipr.execution.loop_view import loop_view
from aipr.execution.pausing import pause_is_over, pause_object, pause_task
from aipr.execution.reads import refuse_reads
from aipr.execution.waiting import Waiting, as_waiting_pass, open_pass, pause_tasks, stop_for
from aipr.jsonio import as_number
from aipr.model import (
    CONTINUE_TARGET,
    JsonObject,
    JsonValue,
    KindName,
    Loop,
    LoopPass,
    Procedure,
    Step,
    StepContext,
)
from aipr.paths import last_word, resolve_path
from aipr.ports import Cancellation, PauseStore, RunStore, loop_positions
from aipr.runs.position import (
    FinishedPass,
    GivenAnswer,
    OpenLoop,
    OtherPass,
    Position,
    WaitingPass,
    position_json,
)
from aipr.runs.run_entries import add_entry
from aipr.runs.version import RunVersion

RUN_FILE_FORMAT_VERSION = 1
"""Raised when a key of the run file is removed or changes its meaning; a new key does not."""


@dataclass(frozen=True, kw_only=True)
class RunFailure:
    """Why a run failed, and at which step or, when a loop itself failed, at which loop."""

    code: str
    message: str
    step: str | None = None
    loop: str | None = None
    details: JsonObject = field(default_factory=dict)


@dataclass(frozen=True, kw_only=True)
class RunResult:
    """How a run ended: only "done" means it has a result."""

    run_id: str
    status: Literal["done", "failed", "cancelled", "paused"]
    result: JsonObject | None = None
    failure: RunFailure | None = None
    pause: JsonObject | None = None


type Halt = RunResult | Waiting
"""Why a walk stops before its end: the run ended, or a pass waits for an answer."""


def no_instant() -> str:
    """The instant of a run nobody dates."""
    return ""


@dataclass(frozen=True)
class Clocks:
    """The clocks of a run: when a step ended (None: not recorded), a monotonic one, and the
    instant a pause began, which is always told."""

    stamp: Callable[[], str] | None = None
    monotonic: Callable[[], float] = no_clock
    instant: Callable[[], str] = no_instant


@dataclass(frozen=True)
class RunIdentity:
    """What a run is: its id, its procedure version, who follows it and who may stop it."""

    run_id: str
    version: RunVersion
    observer: RunObserver = field(default_factory=NullObserver)
    cancellation: Cancellation | None = None
    pausing: frozenset[str] = frozenset()
    """The steps at which the run stops for whoever drives it to answer."""


def _entry(step: str, kind: str, status: str, attempts: int) -> JsonObject:
    return {"step": step, "kind": kind, "status": status, "attempts": attempts}


def _step_input(step: Step, visible: Step, state: JsonObject) -> JsonObject:
    """What the step read: the declared fields for Start, else the keys read that exist."""
    if step.kind == "start":
        return {item.name: state[item.name] for item in step.produces if item.name in state}
    return read_state(visible, state)


def _step_result(step: Step, outcome: StepOutcome) -> JsonObject:
    """What the step produced, without the key that groups its answers."""
    if step.kind == "start":
        return {}
    if outcome.result is not None:
        return outcome.result
    if step.groups_answers:
        held = outcome.updates.get(step.produces[0].name)
        return held if isinstance(held, dict) else {}
    return dict(outcome.updates)


def _loop_failure(
    loop: Loop, code: str, reason: str, details: JsonObject | None = None
) -> RunFailure:
    return RunFailure(code=code, message=reason, loop=loop.name, details=details or {})


def _reads_fit(step: Step, visible: Step, state: JsonObject) -> bool:
    """Whether a step could run: nobody is asked at one whose reads fail it."""
    try:
        refuse_reads(step, visible, state)
    except StepFailedError:
        return False
    return True


def _collected_values(passes: Mapping[int, OtherPass]) -> list[JsonValue]:
    """The values the finished passes collected, in pass order."""
    return [each.value for _, each in sorted(passes.items()) if isinstance(each, FinishedPass)]


def _failure_record(failure: RunFailure) -> JsonObject:
    """The failure as the run file keeps it; only the failure of a loop has the key "loop"."""
    loop: JsonObject = {} if failure.loop is None else {"loop": failure.loop}
    return {
        "code": failure.code,
        "step": failure.step,
        "message": failure.message,
        **loop,
        **failure.details,
    }


@dataclass(frozen=True)
class Answering:
    """The accepted answers to a pause that a resume saves before anything runs."""

    pause_id: int
    entries: list[JsonValue]
    """The trace entry of each answered task."""
    given: tuple[GivenAnswer, ...]
    store: PauseStore


@dataclass(frozen=True)
class Resumption:
    """What a run takes from the run file it goes on from, already copied."""

    position: Position
    state: JsonObject
    trace: list[JsonValue]
    resumes: list[JsonValue]
    """The earlier resumes, and the one that this resume adds."""
    answering: Answering | None = None
    """The answers to its pause that the run was given, if it is paused."""


@dataclass
class _Run:
    """The mutable course of one run: state, trace and what loop keys are built from."""

    procedure: Procedure
    executors: Mapping[KindName, Executor]
    store: RunStore
    identity: RunIdentity
    state: JsonObject
    trace: list[JsonValue] = field(default_factory=list)
    exited: dict[str, int] = field(default_factory=dict)
    """The passes each loop behind ran, in the order the loops exited."""
    resolutions: dict[str, JsonObject | None] = field(default_factory=dict)
    """The latest Until check of each loop, kept for its trace entry."""
    passes: list[LoopPass] = field(default_factory=list)
    """The passes running now, outermost loop first."""
    scope: JsonObject = field(default_factory=dict)
    """The Over item of the pass running now; it belongs to the loop, not to the state."""
    clocks: Clocks = Clocks()
    opened: list[OpenLoop] = field(default_factory=list)
    """What each pass of `passes` needs to be gone back into."""
    resumes: list[JsonValue] = field(default_factory=list)
    pending: Position | None = None
    """Where a resumed run goes back in; None for a run that starts, or once it is back."""
    ended: str | None = None
    """Where the flow goes after what the run goes back into, if that had ended."""
    answers: list[GivenAnswer] = field(default_factory=list)
    """The accepted answers to pauses that their steps have not used yet."""

    @property
    def observer(self) -> RunObserver:
        return self.identity.observer

    def execute(self) -> RunResult:
        """Walk the procedure, then tell the observer how the run ended."""
        result = self._walk()
        self.observer.notify(RunFinished(run_id=self.identity.run_id, status=result.status))
        return result

    def _finished(self, step: Step, status: Literal["ok", "failed", "cancelled"]) -> None:
        """Tell the observer a step ended; the run file already holds it."""
        self.observer.notify(
            StepFinished(
                run_id=self.identity.run_id,
                step=step.name,
                status=status,
                passes=loop_positions(self.passes),
            )
        )

    def _begin(self, first: str) -> str:
        """Where the walk of the procedure, or of a pass, starts: at `first` unless going back in.

        A resumed run goes down its open loops, one `_begin` for each, then to its step.
        """
        pending = self.pending
        if pending is None:
            return first
        if len(self.passes) < len(pending.loops):
            return pending.loops[len(self.passes)].loop
        self.pending = None
        self.ended = pending.next
        return pending.step

    def _walk(self) -> RunResult:
        name = self._begin(self.procedure.steps[0].name)
        while name:
            loop = self.procedure.find_loop(name)
            if loop is not None:
                after = self._loop(loop)
                if not isinstance(after, str):
                    return self._settled(after)
                name = after
                continue
            outcome = self._step(self.procedure.step(name))
            if not isinstance(outcome, StepOutcome):
                return self._settled(outcome)
            if outcome.result is not None:
                return RunResult(run_id=self.identity.run_id, status="done", result=outcome.result)
            name = outcome.next_step
        return self._failed(RunFailure(code="", message=""))

    def _settled(self, halt: Halt) -> RunResult:
        """The result of a walk that stopped: a pass that waits pauses the whole run."""
        return halt if isinstance(halt, RunResult) else self._pause(halt)

    def _visible(self, step: Step) -> tuple[Step, JsonObject]:
        """The step and state as the step sees them, loop keys included."""
        state = {**loop_view(self.passes, self.exited), **self.state, **self.scope}
        reads: list[str] = []
        for key in step.reads:
            field_name = self._aggregation_field(key, state)
            if field_name is None:
                reads.append(key)
            else:
                reads.append(field_name[0])
                state[field_name[0]] = field_name[1]
        return replace(step, reads=tuple(reads)), state

    @staticmethod
    def _aggregation_field(key: str, state: JsonObject) -> tuple[str, JsonValue] | None:
        """A dotted path arrives under its last word, whatever its depth."""
        if "." not in key:
            return None
        held, value = resolve_path(state, key)
        return (last_word(key), value) if held else None

    def _marks(self) -> JsonObject:
        """The pass of the innermost loop around, and of every loop around, outermost first."""
        if not self.passes:
            return {}
        listed: list[JsonValue] = [{"loop": each.loop, "pass": each.number} for each in self.passes]
        return {"pass": self.passes[-1].number, "passes": listed}

    def _record_failure(self, step: Step, failure: StepFailedError, marks: JsonObject) -> RunResult:
        """Trace the failed step, save the failed run and report it."""
        attempts = len(failure.attempt_log) or failure.attempts
        failed = _entry(step.name, step.kind, "failed", attempts) | marks
        if failure.attempt_log:
            failed["log"] = failure.attempt_log
        add_entry(self.trace, failed)
        told = RunFailure(
            code=failure.code, message=failure.reason, step=step.name, details=failure.details
        )
        self._save("failed", failure=told, at=self._here(step.name))
        self._finished(step, "failed")
        return self._failed(told)

    def _record_cancelled(
        self, step: Step, cut: StepCancelledError, marks: JsonObject
    ) -> RunResult:
        """Trace the step cut while it ran, with the attempts it made, and save the run."""
        entry = _entry(step.name, step.kind, "cancelled", len(cut.attempt_log)) | marks
        if cut.attempt_log:
            entry["log"] = cut.attempt_log
        add_entry(self.trace, entry)
        self._save("cancelled", at=self._here(step.name))
        self._finished(step, "cancelled")
        return RunResult(run_id=self.identity.run_id, status="cancelled")

    def _record_success(
        self,
        step: Step,
        outcome: StepOutcome,
        marks: JsonObject,
        step_input: JsonObject,
        began: float,
    ) -> None:
        """Trace the step that ran and save the run as it stands after it."""
        entry = _entry(step.name, step.kind, "ok", outcome.attempts) | marks | outcome.extra
        if step.kind == "route":
            # As written: its executor sees only the last word of a dotted path.
            entry["read"] = step.reads[0] if step.reads else None
        entry["input"] = step_input
        entry["result"] = _step_result(step, outcome)
        waited_seconds = as_number(outcome.extra.get("waited_seconds", 0)) or 0.0
        entry["seconds"] = max(0.0, round(self.clocks.monotonic() - began - waited_seconds, 3))
        if self.clocks.stamp is not None:
            entry["at"] = self.clocks.stamp()
        if outcome.attempt_log:
            entry["log"] = outcome.attempt_log
        add_entry(self.trace, entry)
        if outcome.result is None:
            self._save("running", at=self._here(step.name, outcome.next_step))
        else:
            self._save("done", outcome.result)
        self._finished(step, "ok")

    def _here(self, name: str, after: str | None = None) -> Position:
        """Where the run goes on if it is resumed: at the step `name`, in the loops it is in, or
        after the step or loop `name`, which ended and goes to `after`."""
        return Position(name, self.exited, tuple(self.opened), tuple(self.answers), after)

    def _take_ended(self) -> str | None:
        """Where the flow goes after what had ended when the run was cut; told once."""
        after, self.ended = self.ended, None
        return after

    def _record(
        self,
        status: str,
        result: JsonObject | None = None,
        failure: RunFailure | None = None,
        at: Position | None = None,
        pause: JsonObject | None = None,
    ) -> JsonObject:
        """The run file as the run stands now; `at` is where it goes on if it is resumed."""
        record: JsonObject = {
            "format_version": RUN_FILE_FORMAT_VERSION,
            "run_id": self.identity.run_id,
            "bundle_id": self.identity.version.bundle_id,
            "config_id": self.identity.version.config_id,
            "status": status,
            "done": status == "done",
            "result": result,
            "state": self.state,
            "trace": self.trace,
        }
        if failure is not None:
            record["failure"] = _failure_record(failure)
        if pause is not None:
            record["pause"] = pause
        if self.resumes:
            record["resumes"] = self.resumes
        if at is not None:
            record["position"] = position_json(at)
        return record

    def _save(
        self,
        status: str,
        result: JsonObject | None = None,
        failure: RunFailure | None = None,
        at: Position | None = None,
        pause: JsonObject | None = None,
    ) -> None:
        """Write the run file as the run stands now."""
        record = self._record(status, result, failure, at, pause)
        self.store.save(self.identity.run_id, record)

    def commit(self, answering: Answering) -> None:
        """Save the accepted answers before any step runs, if their pause is still open.

        The run file says the run is running, has the entries of the answers and, in its
        position, the answers not used yet: a run cut from here can be recovered.
        """
        pending = self.pending
        if pending is None:
            raise UsageError("a run given answers goes back in where it paused")
        for entry in answering.entries:
            if isinstance(entry, dict):
                add_entry(self.trace, entry)
        self.answers.extend(answering.given)
        record = self._record("running", at=replace(pending, answers=tuple(self.answers)))
        if not answering.store.save_if_paused(self.identity.run_id, record, answering.pause_id):
            raise pause_is_over(self.identity.run_id, answering.pause_id)

    def _failed(self, failure: RunFailure) -> RunResult:
        return RunResult(run_id=self.identity.run_id, status="failed", failure=failure)

    def _cancelled(self, step: Step) -> RunResult | None:
        """Stop the run before a step if the caller asked: it keeps what ran, and did not fail."""
        cancellation = self.identity.cancellation
        if cancellation is None or not cancellation.requested():
            return None
        self._save("cancelled", at=self._here(step.name))
        return RunResult(run_id=self.identity.run_id, status="cancelled")

    def _waits(self, step: Step, visible: Step, state: JsonObject) -> Waiting:
        """The flow stopped at a step that waits for an answer from outside."""
        task = pause_task(self.procedure, step, visible, state, self.passes)
        return Waiting(
            step.name, dict(self.state), dict(self.exited), tuple(self.opened), ((step.name, task),)
        )

    def _pause(self, waiting: Waiting) -> RunResult:
        """Stop the run where its first pass waits, with a task for each pass waiting there."""
        self.state, self.exited = dict(waiting.state), dict(waiting.exited)
        self.opened = list(waiting.loops)
        tasks = pause_tasks(waiting)
        pause = pause_object(len(self.resumes) + 1, waiting.step, self.clocks.instant(), tasks)
        self._save("paused", at=self._here(waiting.step), pause=pause)
        return RunResult(run_id=self.identity.run_id, status="paused", pause=pause)

    def _take_answer(self, step: Step) -> GivenAnswer | None:
        """The accepted answer for this step at the passes running now, taken out of the run."""
        marks = tuple((each.loop, each.number) for each in self.passes)
        for given in self.answers:
            if given.step == step.name and given.passes == marks:
                self.answers.remove(given)
                return given
        return None

    def _answered(self, step: Step, given: GivenAnswer) -> StepOutcome:
        """Use an answer taken from outside: its entry is in the trace since it was accepted."""
        where = loop_positions(self.passes)
        run_id = self.identity.run_id
        self.observer.notify(
            StepStarted(run_id=run_id, step=step.name, kind=step.kind, passes=where)
        )
        self.observer.notify(
            AttemptAccepted(run_id=run_id, step=step.name, attempt=1, passes=where)
        )
        self.state.update(given.updates)
        self._save("running", at=self._here(step.name, step.next_step))
        self._finished(step, "ok")
        return StepOutcome(given.updates, step.next_step)

    def _already(self, step: Step) -> StepOutcome | None:
        """The outcome of a step that is not to run: it had ended, or its answer was given."""
        after = self._take_ended()
        if after is not None:
            return StepOutcome(next_step=after)
        given = self._take_answer(step)
        return None if given is None else self._answered(step, given)

    def _step(self, step: Step) -> StepOutcome | Halt:
        already = self._already(step)
        if already is not None:
            return already
        stopped = self._cancelled(step)
        if stopped is not None:
            return stopped
        visible, state = self._visible(step)
        if step.name in self.identity.pausing and _reads_fit(step, visible, state):
            return self._waits(step, visible, state)
        marks = self._marks()
        loop_pass = (
            replace(self.passes[-1], enclosing=tuple(self.passes[:-1])) if self.passes else None
        )
        history = run_history(self.trace, self.procedure, self.passes) if step.history else None
        self.observer.notify(
            StepStarted(
                run_id=self.identity.run_id,
                step=step.name,
                kind=step.kind,
                passes=loop_positions(self.passes),
            )
        )
        began = self.clocks.monotonic()
        try:
            refuse_reads(step, visible, state)
            context = StepContext(loop_pass, history, self.identity.run_id)
            outcome = self.executors[step.kind](visible, state, context)
        except StepFailedError as failure:
            return self._record_failure(step, failure, marks)
        except StepCancelledError as cut:
            return self._record_cancelled(step, cut, marks)
        self.state.update(outcome.updates)
        # Start reads nothing from before it: its input is what it has just kept.
        step_input = _step_input(step, visible, self.state if step.kind == "start" else state)
        self._record_success(step, outcome, marks, step_input, began)
        return outcome

    def _in_sight(self, key: str) -> JsonValue:
        """The value of `key` where the flow is: the item of an outer loop is in the scope."""
        return {**self.state, **self.scope}.get(key)

    def _holds(self, loop: Loop) -> bool:
        watched = self._in_sight(loop.until_key)
        if loop.until_aggregation:
            if not isinstance(watched, dict):
                self.resolutions[loop.name] = None
                return False
            watched = watched.get(loop.until_aggregation)
        if watched is None:
            self.resolutions[loop.name] = None
            return False
        resolved = resolve_answer(loop.until_check, loop.until, watched)
        self.resolutions[loop.name] = {
            "answer": loop.until,
            **{key: found for key, found in resolved.items() if key != "source"},
        }
        return resolved["holds"] is True

    def _loop(self, loop: Loop) -> str | Halt:
        """Run the passes of a loop; returns where the flow goes next or why the walk stopped."""
        after = self._take_ended()
        if after is not None:
            return after
        opened = self._open(loop)
        if isinstance(opened, RunResult):
            return opened
        if loop.form == "times":
            return self._each(loop, opened, [{} for _ in range(loop.at_most)], "times")
        if loop.form == "over":
            return self._each(loop, opened, [{loop.item: item} for item in opened.items], "items")
        if loop.form == "for":
            return self._for(loop, opened)
        return self._until(loop, opened)

    def _open(self, loop: Loop) -> OpenLoop | RunResult:
        """The loop at its first pass, its list read once; or in the pass the run goes back into."""
        if self.pending is not None:
            return self.pending.loops[len(self.passes)]
        self.exited.pop(loop.name, None)
        if loop.form in ("times", "until"):
            return OpenLoop(loop.name, 1)
        items = self._items(loop)
        if isinstance(items, RunResult):
            return items
        opened = OpenLoop(loop.name, 1, tuple(items))
        if loop.form == "over":
            return opened
        return replace(opened, state=dict(self.state), exited=dict(self.exited))

    def _until(self, loop: Loop, opened: OpenLoop) -> str | Halt:
        if self.pending is None and self._holds(loop):
            return self._leave(loop, 0, "until")
        number = opened.number
        while True:
            ended = self._pass(loop, replace(opened, number=number), loop.at_most)
            if not isinstance(ended, bool):
                return ended
            if ended or self._holds(loop):
                return self._leave(loop, number, "until")
            if number >= loop.at_most:
                if loop.else_exit:
                    return self._leave(loop, number, "cap")
                return self._fail_cap(loop, number)
            number += 1

    def _each(
        self, loop: Loop, opened: OpenLoop, scopes: list[JsonObject], reason: str
    ) -> str | Halt:
        """One pass per scope, in order; no answer is checked and no cap can be hit.

        An Over is a fold: the item of the pass is kept out of the state.
        """
        outer = self.scope
        for number in range(opened.number, len(scopes) + 1):
            self.scope = {**outer, **scopes[number - 1]}
            ended = self._pass(loop, replace(opened, number=number), len(scopes))
            if not isinstance(ended, bool):
                return ended
        self.scope = outer
        return self._leave(loop, len(scopes), reason)

    def _items(self, loop: Loop) -> list[JsonValue] | RunResult:
        """The list a loop goes over, read once; a failed run if it is not a list or too long."""
        items = self._in_sight(loop.items)
        if not isinstance(items, list):
            return self._fail_loop(loop, "invalid_input", f"{loop.items} is not a list")
        if len(items) > loop.at_most:
            reason = f"loop_cap: {loop.name} has {len(items)} items, At_Most {loop.at_most}"
            return self._fail_at_cap(loop, 0, len(items), reason)
        return items

    def _fail_loop(self, loop: Loop, code: str, reason: str) -> RunResult:
        """Save the run as failed in a loop and return its result."""
        failure = _loop_failure(loop, code, reason)
        self._save("failed", failure=failure)
        return self._failed(failure)

    def _carried(self, opened: OpenLoop, around: int) -> dict[int, OtherPass]:
        """The passes of a For the run goes back into, by pass; `around` loops are outside it.

        When a pass of the For waits, the pass the run is in is one more that waits its turn.
        """
        known: dict[int, OtherPass] = {
            number: FinishedPass(number, value)
            for number, value in enumerate(opened.collected, start=1)
        }
        known.update((each.number, each) for each in opened.others)
        pending = self.pending
        if pending is not None and opened.others:
            inside = pending.loops[around + 1 :]
            known[opened.number] = WaitingPass(
                opened.number,
                dict(self.state),
                pending.step,
                dict(pending.exited),
                inside,
                pending.next,
            )
            self.pending = None
        return known

    def _go_back_into(self, waiting: WaitingPass, opened: OpenLoop) -> None:
        """Set up the walk of a pass that was left waiting: its state and where it goes in."""
        self.state, self.exited = dict(waiting.state), dict(waiting.exited)
        loops = (*self.opened, opened, *waiting.loops)
        self.pending = Position(waiting.step, dict(waiting.exited), loops, next=waiting.next)

    def _for(self, loop: Loop, opened: OpenLoop) -> str | Halt:
        """Each pass starts from the state at the loop; only the collected values come out.

        A pass that reaches a step that pauses is left there and the next one goes on; the run
        stops when every pass has ended or waits.
        """
        entry = opened.state or {}
        outer = self.scope
        total = len(opened.items)
        around = len(self.opened)
        others = self._carried(opened, around)
        waited: dict[int, Waiting] = {}
        for number in range(1, total + 1):
            carried = others.pop(number, None)
            if isinstance(carried, FinishedPass):
                others[number] = carried
                continue
            self.scope = {**outer, loop.item: opened.items[number - 1]}
            if carried is not None:
                self._go_back_into(carried, opened)
            ended = self._pass(loop, open_pass(opened, number, others), total)
            if isinstance(ended, RunResult):
                return ended
            if isinstance(ended, Waiting):
                waited[number] = ended
                others[number] = as_waiting_pass(number, ended, around)
            else:
                others[number] = FinishedPass(number, self.state.get(loop.collect))
            self.state, self.exited = dict(entry), dict(opened.exited)
        self.scope = outer
        if waited:
            return stop_for(opened, tuple(self.opened), others, waited)
        if loop.into:
            self.state = {**self.state, loop.into: _collected_values(others)}
        return self._leave(loop, total, "items")

    def _pass(self, loop: Loop, opened: OpenLoop, total: int) -> bool | Halt:
        """One pass from the first body element; True when the Until key held inside the body."""
        self.passes.append(LoopPass(loop.name, opened.number, total, loop.word))
        self.opened.append(opened)
        try:
            return self._walk_body(loop)
        finally:
            self.passes.pop()
            self.opened.pop()

    def _walk_body(self, loop: Loop) -> bool | Halt:
        name = self._begin(self.procedure.first_element(loop))
        while name:
            nested = self.procedure.find_loop(name)
            moved = (
                self._after_nested(loop, nested)
                if nested is not None
                else self._after_step(loop, name)
            )
            if not isinstance(moved, str):
                return moved
            name = moved
        return False

    def _after_nested(self, loop: Loop, nested: Loop) -> str | bool | Halt:
        """Run a nested loop: the next element name ("" ends the pass), or how the pass ended."""
        after = self._loop(nested)
        if not isinstance(after, str):
            return after
        if loop.form == "until" and self._holds(loop):
            return True
        return "" if after == CONTINUE_TARGET else after

    def _after_step(self, loop: Loop, name: str) -> str | bool | Halt:
        """Run a body step: the next element name ("" ends the pass), or how the pass ended."""
        step = self.procedure.step(name)
        outcome = self._step(step)
        if not isinstance(outcome, StepOutcome):
            return outcome
        if any(item.name == loop.until_key for item in step.produces) and self._holds(loop):
            return True
        ends_pass = step.continues or outcome.next_step == CONTINUE_TARGET
        return "" if ends_pass else outcome.next_step

    def _close(
        self,
        loop: Loop,
        passes: int,
        status: str,
        reason: str,
        failure: RunFailure | None = None,
    ) -> None:
        closing: JsonObject = {
            "step": loop.name,
            "kind": "loop",
            "status": status,
            "iterations": passes,
            "reason": reason,
            **self._marks(),
        }
        if loop.form == "until":
            closing["resolution"] = self.resolutions.get(loop.name)
        add_entry(self.trace, closing)
        if status == "failed":
            self._save("failed", failure=failure)
        else:
            self._save("running", at=self._here(loop.name, loop.exit))

    def _leave(self, loop: Loop, passes: int, reason: str) -> str:
        self.exited[loop.name] = passes
        self._close(loop, passes, "ok", reason)
        return loop.exit

    def _fail_cap(self, loop: Loop, passes: int) -> RunResult:
        reason = (
            f"loop_cap: {loop.name} ran {passes} passes, At_Most {loop.at_most}, "
            f"and {loop.until_condition} never held"
        )
        return self._fail_at_cap(loop, passes, passes, reason)

    def _fail_at_cap(self, loop: Loop, passes: int, count: int, reason: str) -> RunResult:
        """Close a loop as failed after `passes`; `count` is what reached or broke its cap."""
        failure = _loop_failure(loop, "loop_cap", reason, {"cap": loop.at_most, "count": count})
        self._close(loop, passes, "failed", "cap", failure)
        return self._failed(failure)


def run_procedure(
    procedure: Procedure,
    inputs: JsonObject,
    executors: Mapping[KindName, Executor],
    store: RunStore,
    identity: RunIdentity,
    clocks: Clocks = Clocks(),
) -> RunResult:
    """Walk the procedure from Start to End; a failed step ends the run with its reason.

    Bad inputs are refused first: a run that cannot start calls no port, not even its observer.
    """
    refuse_bad_inputs(procedure.steps[0], inputs)
    return _Run(procedure, executors, store, identity, dict(inputs), clocks=clocks).execute()


def resume_procedure(
    procedure: Procedure,
    resumption: Resumption,
    executors: Mapping[KindName, Executor],
    store: RunStore,
    identity: RunIdentity,
    clocks: Clocks = Clocks(),
) -> RunResult:
    """Walk on from the position of a run that failed at a step, was cancelled or is paused.

    The step starts over, from the state before it; nothing is saved until it has ended. Given
    the accepted answers to its pause, the run saves them first and the step uses its answer.
    """
    run = _Run(
        procedure,
        executors,
        store,
        identity,
        resumption.state,
        trace=resumption.trace,
        exited=resumption.position.exited,
        clocks=clocks,
        resumes=resumption.resumes,
        pending=resumption.position,
        answers=list(resumption.position.answers),
    )
    if resumption.answering is not None:
        run.commit(resumption.answering)
    return run.execute()
