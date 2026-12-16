"""The runner: a plain loop over the state machine that writes the run file after every step."""

from collections.abc import Callable, Mapping
from dataclasses import dataclass, field, replace

from aipr.aggregate import resolve_answer
from aipr.errors import StepFailedError
from aipr.executors import Executor, StepOutcome, no_clock, read_state
from aipr.history import run_history
from aipr.loop_keys import loop_view
from aipr.model import (
    CONTINUE_TARGET,
    Aggregation,
    JsonObject,
    JsonValue,
    Loop,
    LoopPass,
    Procedure,
    Step,
    StepContext,
)
from aipr.paths import last_word, resolve_path
from aipr.ports import RunStore
from aipr.reads import refuse_reads


@dataclass(frozen=True)
class RunResult:
    """How a run ended."""

    run_id: str
    done: bool
    result: JsonObject
    failed_step: str = ""
    reason: str = ""
    code: str = ""


@dataclass(frozen=True)
class Clocks:
    """The clocks of a run: when a step ended (None: not recorded) and a monotonic one."""

    stamp: Callable[[], str] | None = None
    monotonic: Callable[[], float] = no_clock


def _entry(step: str, kind: str, status: str, attempts: int) -> JsonObject:
    return {"step": step, "kind": kind, "status": status, "attempts": attempts}


def _step_input(step: Step, visible: Step, state: JsonObject) -> JsonObject:
    """What the step read: the declared fields for Start, else the keys read that exist."""
    if step.kind == "start":
        return {item.name: state[item.name] for item in step.produces if item.name in state}
    return read_state(visible, state)


def _step_result(step: Step, outcome: StepOutcome) -> JsonObject:
    """What the step produced, with the key of a Decide or Aggregate peeled off."""
    if step.kind == "start":
        return {}
    if outcome.result is not None:
        return outcome.result
    if step.kind in ("decide", "aggregate"):
        held = outcome.updates.get(step.produces[0].name)
        return held if isinstance(held, dict) else {}
    return dict(outcome.updates)


def _loop_failure(loop: Loop, code: str, reason: str) -> JsonObject:
    return {"code": code, "step": None, "message": reason, "loop": loop.name}


@dataclass
class _Run:
    """The mutable course of one run: state, trace and what loop keys are built from."""

    procedure: Procedure
    executors: Mapping[str, Executor]
    store: RunStore
    run_id: str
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
    stamp: Callable[[], str] | None = None
    """Tells when a step finished, for the trace entry; none when no one records the run."""
    monotonic: Callable[[], float] = no_clock

    def execute(self) -> RunResult:
        name = self.procedure.steps[0].name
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
                return RunResult(self.run_id, True, outcome.result)
            name = outcome.next_step
        return RunResult(self.run_id, False, {})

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
        detail: JsonObject = {
            "code": failure.code,
            "step": step.name,
            "message": failure.reason,
            **failure.details,
        }
        self._save("failed", failure=detail)
        return self._failed(step.name, detail)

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
            entry["read"] = step.reads[0] if step.reads else None
        entry["input"] = step_input
        entry["result"] = _step_result(step, outcome)
        waited = outcome.extra.get("waited_seconds", 0)
        waited_seconds = float(waited) if isinstance(waited, int | float) else 0.0
        entry["seconds"] = max(0.0, round(self.monotonic() - began - waited_seconds, 3))
        if self.stamp is not None:
            entry["at"] = self.stamp()
        if outcome.attempt_log:
            entry["log"] = outcome.attempt_log
        self.trace.append(entry)
        self._save("running" if outcome.result is None else "done", outcome.result)

    def _save(
        self,
        status: str,
        result: JsonObject | None = None,
        failure: JsonObject | None = None,
    ) -> None:
        """Write the run file as the run stands now."""
        record: JsonObject = {
            "run_id": self.run_id,
            "status": status,
            "done": status == "done",
            "result": result,
            "state": self.state,
            "trace": self.trace,
        }
        if failure is not None:
            record["failure"] = failure
        self.store.save(self.run_id, record)

    def _failed(self, name: str, failure: JsonObject) -> RunResult:
        """The result of a run stopped at `name`, told by the failure its run file keeps."""
        reason, code = str(failure["message"]), str(failure["code"])
        return RunResult(self.run_id, False, {}, name, reason, code)

    def _step(self, step: Step) -> StepOutcome | RunResult:
        visible, state = self._visible(step)
        marks = self._marks()
        loop_pass = (
            replace(self.passes[-1], enclosing=tuple(self.passes[:-1])) if self.passes else None
        )
        history = run_history(self.trace, self.procedure, self.passes) if step.history else None
        began = self.monotonic()
        try:
            refuse_reads(step, visible, state)
            outcome = self.executors[step.kind](visible, state, StepContext(loop_pass, history))
        except StepFailedError as failure:
            return self._record_failure(step, failure, marks)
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
        condition = Aggregation(
            name=loop.name,
            mode="all",
            source=loop.until,
            operator=loop.until_operator,
            value=loop.until_value,
            bar=float(loop.until_bar) if loop.until_bar else None,
            line=loop.line,
        )
        resolved = resolve_answer(condition, loop.until, watched)
        self.resolutions[loop.name] = {
            "answer": loop.until,
            **{key: found for key, found in resolved.items() if key != "source"},
        }
        return resolved["holds"] is True

    def _loop(self, loop: Loop) -> str | RunResult:
        """Run the passes of a loop; returns where the flow goes next or the failed run."""
        self.exited.pop(loop.name, None)
        if loop.form == "times":
            return self._each(loop, [{} for _ in range(loop.at_most)], "times")
        if loop.form == "over":
            return self._over(loop)
        if loop.form == "for":
            return self._for(loop)
        return self._until(loop)

    def _until(self, loop: Loop) -> str | RunResult:
        passes = 0
        while True:
            if self._holds(loop):
                return self._leave(loop, passes, "until")
            if passes >= loop.at_most:
                if loop.else_exit:
                    return self._leave(loop, passes, "cap")
                return self._fail_cap(loop, passes)
            passes += 1
            ended = self._pass(loop, passes, loop.at_most)
            if isinstance(ended, RunResult):
                return ended
            if ended:
                return self._leave(loop, passes, "until")

    def _each(self, loop: Loop, scopes: list[JsonObject], reason: str) -> str | RunResult:
        """One pass per scope, in order; no answer is checked and no cap can be hit."""
        outer = self.scope
        for number, scope in enumerate(scopes, 1):
            self.scope = {**outer, **scope}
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
        return self._failed(loop.name, failure)

    def _over(self, loop: Loop) -> str | RunResult:
        """A fold: the list is read once, then one pass per item, the item kept out of the state."""
        items = self._items(loop)
        if isinstance(items, RunResult):
            return items
        return self._each(loop, [{loop.item: item} for item in items], "items")

    def _for(self, loop: Loop) -> str | RunResult:
        """Each pass starts from the state at the loop; only the collected values come out."""
        items = self._items(loop)
        if isinstance(items, RunResult):
            return items
        entry = dict(self.state)
        behind = dict(self.exited)
        collected: list[JsonValue] = []
        outer = self.scope
        for number, item in enumerate(items, 1):
            self.state = dict(entry)
            self.exited = dict(behind)
            self.scope = {**outer, loop.item: item}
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
        name = self.procedure.first_element(loop)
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
        failure: JsonObject | None = None,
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
        failure = _loop_failure(loop, "loop_cap", reason) | {"cap": loop.at_most, "count": count}
        self._close(loop, passes, "failed", "cap", failure)
        return self._failed(loop.name, failure)


def run_procedure(
    procedure: Procedure,
    inputs: JsonObject,
    executors: Mapping[str, Executor],
    store: RunStore,
    run_id: str,
    stamp: Callable[[], str] | None = None,
) -> RunResult:
    """Walk the procedure from Start to End; a failed step ends the run with its reason."""
    return run_timed(procedure, inputs, executors, store, run_id, Clocks(stamp))


def run_timed(
    procedure: Procedure,
    inputs: JsonObject,
    executors: Mapping[str, Executor],
    store: RunStore,
    run_id: str,
    clocks: Clocks,
) -> RunResult:
    """Like run_procedure, with the clocks that time each step."""
    return _Run(
        procedure,
        executors,
        store,
        run_id,
        dict(inputs),
        stamp=clocks.stamp,
        monotonic=clocks.monotonic,
    ).execute()
