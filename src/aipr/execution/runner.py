"""The runner: a plain loop over the state machine that writes the run file after every step."""

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field, replace
from typing import Literal

from aipr.errors import StepCancelledError, StepFailedError
from aipr.execution.aggregate import resolve_answer
from aipr.execution.events import NullObserver, RunFinished, RunObserver, StepFinished, StepStarted
from aipr.execution.executors import Executor, StepOutcome, no_clock, read_state, refuse_bad_inputs
from aipr.execution.history import run_history
from aipr.execution.loop_view import loop_view
from aipr.execution.reads import refuse_reads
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
from aipr.ports import Cancellation, RunStore, loop_positions
from aipr.runs.position import ExitedLoop, OpenLoop, Position, position_json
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
    status: Literal["done", "failed", "cancelled"]
    result: JsonObject | None = None
    failure: RunFailure | None = None


@dataclass(frozen=True)
class Clocks:
    """The clocks of a run: when a step ended (None: not recorded) and a monotonic one."""

    stamp: Callable[[], str] | None = None
    monotonic: Callable[[], float] = no_clock


@dataclass(frozen=True)
class RunIdentity:
    """What a run is: its id, its procedure version, who follows it and who may stop it."""

    run_id: str
    version: RunVersion
    observer: RunObserver = field(default_factory=NullObserver)
    cancellation: Cancellation | None = None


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
class Resumption:
    """What a run takes from the run file it goes on from, already copied."""

    position: Position
    state: JsonObject
    trace: list[JsonValue]
    resumes: list[JsonValue]
    """The earlier resumes, and the one that this resume adds."""


@dataclass
class _Kept:
    """What a loop that is open read when it began; its position keeps it."""

    items: list[JsonValue]
    entry: JsonObject | None = None
    behind: dict[str, int] | None = None
    collected: list[JsonValue] | None = None


@dataclass
class _Pending:
    """The part of a position that the walk has yet to enter again."""

    step: str
    loops: list[OpenLoop]

    def take(self, name: str) -> OpenLoop | None:
        """The open loop of this name if it is the next one to enter again."""
        if self.loops and self.loops[0].loop == name:
            return self.loops.pop(0)
        return None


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
    kept: dict[str, _Kept] = field(default_factory=dict)
    """What each loop open now read when it began."""
    resumes: list[JsonValue] = field(default_factory=list)
    pending: _Pending | None = None
    """Where a resumed run goes back in; None for a run that starts, or once it is back."""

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

    def _begin(self, loop: Loop | None) -> str:
        """Where the walk of the procedure, or of a pass of `loop`, starts.

        A resumed run goes down its open loops, one `_begin` for each, then to its step.
        """
        pending = self.pending
        if pending is None:
            if loop is None:
                return self.procedure.steps[0].name
            return self.procedure.first_element(loop)
        if pending.loops:
            return pending.loops[0].loop
        self.pending = None
        return pending.step

    def _walk(self) -> RunResult:
        name = self._begin(None)
        while name:
            loop = self.procedure.find_loop(name)
            if loop is not None:
                after = self._loop(loop)
                if isinstance(after, RunResult):
                    return after
                name = after
                continue
            outcome = self._step(self.procedure.step(name))
            if isinstance(outcome, RunResult):
                return outcome
            if outcome.result is not None:
                return RunResult(run_id=self.identity.run_id, status="done", result=outcome.result)
            name = outcome.next_step
        return self._failed(RunFailure(code="", message=""))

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
        self.trace.append(failed)
        told = RunFailure(
            code=failure.code, message=failure.reason, step=step.name, details=failure.details
        )
        self._save("failed", failure=told, stopped_at=step)
        self._finished(step, "failed")
        return self._failed(told)

    def _record_cancelled(
        self, step: Step, stopped: StepCancelledError, marks: JsonObject
    ) -> RunResult:
        """Trace the step cut between two attempts, with what it did, and save the cancelled run."""
        entry = _entry(step.name, step.kind, "cancelled", len(stopped.attempt_log)) | marks
        entry["log"] = stopped.attempt_log
        self.trace.append(entry)
        self._save("cancelled", stopped_at=step)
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
        self.trace.append(entry)
        self._save("running" if outcome.result is None else "done", outcome.result)
        self._finished(step, "ok")

    def _position(self, step: Step) -> JsonObject:
        """Where the run goes on if it is resumed: at `step`, in the loops it is in."""
        exited = tuple(ExitedLoop(name, count) for name, count in self.exited.items())
        return position_json(Position(step.name, exited, tuple(self._open(p) for p in self.passes)))

    def _open(self, each: LoopPass) -> OpenLoop:
        kept = self.kept.get(each.loop)
        if kept is None:
            return OpenLoop(each.loop, each.number)
        return OpenLoop(
            each.loop,
            each.number,
            items=tuple(kept.items),
            state=None if kept.entry is None else dict(kept.entry),
            exited=None
            if kept.behind is None
            else tuple(ExitedLoop(name, count) for name, count in kept.behind.items()),
            collected=None if kept.collected is None else tuple(kept.collected),
        )

    def _save(
        self,
        status: str,
        result: JsonObject | None = None,
        failure: RunFailure | None = None,
        stopped_at: Step | None = None,
    ) -> None:
        """Write the run file as the run stands now; `stopped_at` is the step to run next."""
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
        if self.resumes:
            record["resumes"] = self.resumes
        if stopped_at is not None:
            record["position"] = self._position(stopped_at)
        self.store.save(self.identity.run_id, record)

    def _failed(self, failure: RunFailure) -> RunResult:
        return RunResult(run_id=self.identity.run_id, status="failed", failure=failure)

    def _cancelled(self, step: Step) -> RunResult | None:
        """Stop the run before a step if the caller asked: it keeps what ran, and did not fail."""
        cancellation = self.identity.cancellation
        if cancellation is None or not cancellation.requested():
            return None
        self._save("cancelled", stopped_at=step)
        return RunResult(run_id=self.identity.run_id, status="cancelled")

    def _step(self, step: Step) -> StepOutcome | RunResult:
        stopped = self._cancelled(step)
        if stopped is not None:
            return stopped
        visible, state = self._visible(step)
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

    def _loop(self, loop: Loop) -> str | RunResult:
        """Run the passes of a loop; returns where the flow goes next or the failed run.

        A loop the run is going back into goes on in its pass: it has begun already.
        """
        back = None if self.pending is None else self.pending.take(loop.name)
        if back is None:
            self.exited.pop(loop.name, None)
        if loop.form == "times":
            return self._each(loop, [{} for _ in range(loop.at_most)], "times", back)
        if loop.form == "over":
            return self._over(loop, back)
        if loop.form == "for":
            return self._for(loop, back)
        return self._until(loop, back)

    def _until(self, loop: Loop, back: OpenLoop | None) -> str | RunResult:
        passes = 0 if back is None else back.number - 1
        while True:
            if back is None:
                if self._holds(loop):
                    return self._leave(loop, passes, "until")
                if passes >= loop.at_most:
                    if loop.else_exit:
                        return self._leave(loop, passes, "cap")
                    return self._fail_cap(loop, passes)
            back = None
            passes += 1
            ended = self._pass(loop, passes, loop.at_most)
            if isinstance(ended, RunResult):
                return ended
            if ended:
                return self._leave(loop, passes, "until")

    def _each(
        self, loop: Loop, scopes: list[JsonObject], reason: str, back: OpenLoop | None
    ) -> str | RunResult:
        """One pass per scope, in order; no answer is checked and no cap can be hit."""
        outer = self.scope
        for number in range(1 if back is None else back.number, len(scopes) + 1):
            self.scope = {**outer, **scopes[number - 1]}
            ended = self._pass(loop, number, len(scopes))
            if isinstance(ended, RunResult):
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

    def _listed(self, loop: Loop, back: OpenLoop | None) -> list[JsonValue] | RunResult:
        """The list of an Over or a For: read when the loop begins, as it was after."""
        return self._items(loop) if back is None else list(back.items or ())

    def _over(self, loop: Loop, back: OpenLoop | None) -> str | RunResult:
        """A fold: the list is read once, then one pass per item, the item kept out of the state."""
        items = self._listed(loop, back)
        if isinstance(items, RunResult):
            return items
        self.kept[loop.name] = _Kept(items)
        return self._each(loop, [{loop.item: item} for item in items], "items", back)

    def _for_origin(
        self, back: OpenLoop | None
    ) -> tuple[JsonObject, dict[str, int], list[JsonValue]]:
        """The state and exits each pass of a For starts from, and what it has collected."""
        if back is None:
            return dict(self.state), dict(self.exited), []
        exited = {each.loop: each.iterations for each in back.exited or ()}
        return dict(back.state or {}), exited, list(back.collected or ())

    def _for(self, loop: Loop, back: OpenLoop | None) -> str | RunResult:
        """Each pass starts from the state at the loop; only the collected values come out."""
        items = self._listed(loop, back)
        if isinstance(items, RunResult):
            return items
        entry, behind, collected = self._for_origin(back)
        self.kept[loop.name] = _Kept(items, entry, behind, collected)
        outer = self.scope
        for number in range(1 if back is None else back.number, len(items) + 1):
            if back is None:
                self.state = dict(entry)
                self.exited = dict(behind)
            back = None
            self.scope = {**outer, loop.item: items[number - 1]}
            ended = self._pass(loop, number, len(items))
            if isinstance(ended, RunResult):
                return ended
            collected.append(self.state.get(loop.collect))
        self.scope = outer
        self.exited = behind
        self.state = {**entry, loop.into: collected} if loop.into else entry
        return self._leave(loop, len(items), "items")

    def _pass(self, loop: Loop, number: int, total: int) -> bool | RunResult:
        """One pass from the first body element; True when the Until key held inside the body."""
        self.passes.append(LoopPass(loop.name, number, total, loop.word))
        try:
            return self._walk_body(loop)
        finally:
            self.passes.pop()

    def _walk_body(self, loop: Loop) -> bool | RunResult:
        name = self._begin(loop)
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

    def _after_nested(self, loop: Loop, nested: Loop) -> str | bool | RunResult:
        """Run a nested loop: the next element name ("" ends the pass), or how the pass ended."""
        after = self._loop(nested)
        if isinstance(after, RunResult):
            return after
        if loop.form == "until" and self._holds(loop):
            return True
        return "" if after == CONTINUE_TARGET else after

    def _after_step(self, loop: Loop, name: str) -> str | bool | RunResult:
        """Run a body step: the next element name ("" ends the pass), or how the pass ended."""
        step = self.procedure.step(name)
        outcome = self._step(step)
        if isinstance(outcome, RunResult):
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
        self.trace.append(closing)
        self._save("failed" if status == "failed" else "running", failure=failure)

    def _leave(self, loop: Loop, passes: int, reason: str) -> str:
        self.kept.pop(loop.name, None)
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
    """Walk on from the position of a run that failed at a step or was cancelled.

    The step starts over, from the state before it; nothing is saved until it has ended.
    """
    position = resumption.position
    return _Run(
        procedure,
        executors,
        store,
        identity,
        resumption.state,
        trace=resumption.trace,
        exited={each.loop: each.iterations for each in position.exited},
        clocks=clocks,
        resumes=resumption.resumes,
        pending=_Pending(position.step, list(position.loops)),
    ).execute()
