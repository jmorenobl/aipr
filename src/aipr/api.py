"""The public surface of aipr as a library: make a procedure folder, load it and run it.

What is in `__all__` is public and nothing else. It builds no adapter: the caller gives the
ports of a run.
"""

from collections.abc import Callable, Mapping
from copy import deepcopy
from dataclasses import dataclass, field, replace
from datetime import datetime
from pathlib import Path

from aipr.authoring.make import (
    MakeContext,
    MakeOptions,
    MakePorts,
    MakeResult,
    Outcome,
    make_folder,
)
from aipr.errors import (
    AgentUnavailableError,
    AiprError,
    AnswerProblem,
    AnswersRefusedError,
    CallCancelledError,
    Diagnostic,
    ProcedureError,
    StoreError,
    UsageError,
)
from aipr.execution.agent_step import AgentExecutor, as_written
from aipr.execution.answering import (
    AnswerGates,
    Arrival,
    PausedAt,
    accepted_answers,
    answers_by_task,
    check_answers,
    read_pause,
)
from aipr.execution.decide import DecideExecutor
from aipr.execution.events import (
    AttemptAccepted,
    AttemptRejected,
    NullObserver,
    RunEvent,
    RunFinished,
    RunObserver,
    StepFinished,
    StepStarted,
)
from aipr.execution.executors import Executor, ScriptExecutor, build_registry, refuse_bad_inputs
from aipr.execution.pausing import pause_is_over
from aipr.execution.runner import (
    Answering,
    Clocks,
    Resumption,
    RunFailure,
    RunIdentity,
    RunResult,
    resume_procedure,
    run_procedure,
)
from aipr.jsonio import is_json
from aipr.loading.loader import LoadedFolder, read_folder, read_version
from aipr.model import DecisionModel, JsonObject, JsonValue, KindName, PauseAnswers, Procedure
from aipr.ports import (
    AgentPort,
    AgentReply,
    AgentRequest,
    Cancellation,
    CandidateCheck,
    Clock,
    DecisionPort,
    HttpReply,
    LoopPosition,
    MakeAttempt,
    MakeCandidate,
    MakeObserver,
    PauseStore,
    Reference,
    RunStore,
    ScriptPort,
    ScriptResult,
    Usage,
)
from aipr.runs.position import read_position
from aipr.runs.record import RecordMeta, build_record, format_instant
from aipr.runs.run_ids import require_plain_run_id
from aipr.runs.version import RunVersion
from aipr.validation.warnings import procedure_warnings
from aipr.views.graph import graph_data

__all__ = (
    "AgentPort",
    "AgentReply",
    "AgentRequest",
    "AgentUnavailableError",
    "AiprError",
    "AnswerProblem",
    "AnswersRefusedError",
    "AttemptAccepted",
    "AttemptRejected",
    "CallCancelledError",
    "Cancellation",
    "CandidateCheck",
    "Clock",
    "DecisionModel",
    "DecisionPort",
    "Diagnostic",
    "HttpReply",
    "JsonObject",
    "JsonValue",
    "LoadedProcedure",
    "LoopPosition",
    "MakeAttempt",
    "MakeCandidate",
    "MakeContext",
    "MakeObserver",
    "MakeOptions",
    "MakePorts",
    "MakeResult",
    "PauseAnswers",
    "PauseStore",
    "ProcedureError",
    "Reference",
    "RunEvent",
    "RunFailure",
    "RunFinished",
    "RunObserver",
    "RunOptions",
    "RunPorts",
    "RunResult",
    "RunStore",
    "ScriptPort",
    "ScriptResult",
    "StartInput",
    "StepFinished",
    "StepStarted",
    "StoreError",
    "Usage",
    "UsageError",
    "aip_record",
    "cancel",
    "graph",
    "load",
    "make",
    "resume",
    "run",
)


@dataclass(frozen=True, kw_only=True)
class StartInput:
    """An input that Start declares."""

    name: str
    type: str
    labels: tuple[str, ...] = ()
    description: str = ""


@dataclass(frozen=True, kw_only=True)
class LoadedProcedure:
    """A valid folder, read once. Only `load` makes one."""

    folder: Path
    name: str
    bundle_id: str
    config_id: str | None
    inputs: tuple[StartInput, ...]
    """What Start declares, in its order."""
    warnings: tuple[Diagnostic, ...] = ()
    """What the folder has that is not an error."""
    _content: LoadedFolder = field(repr=False)
    _target: str = field(repr=False)
    """The full path of the folder when it was read: the program may change directory later."""


@dataclass(frozen=True, kw_only=True)
class RunPorts:
    """What a run needs from outside. Ports shared by several runs must be thread-safe."""

    agent: AgentPort | None
    """Answers the steps that do not pause; None pauses the run at every Task_Agent."""
    scripts: ScriptPort
    store: RunStore
    clock: Clock
    decisions: DecisionPort | None = None
    """Needed when the procedure has a Decide step."""
    judge_for: Callable[[str], AgentPort | None] | None = None
    """Turns the `judge` text of aipr.toml into an agent, or None when it cannot: the run is then
    refused. Needed when a step has a judge."""
    observer: RunObserver | None = None
    """Is told each event of the run, in order."""
    cancellation: Cancellation | None = None
    """Asked whether the run has to stop, at least before each step."""


@dataclass(frozen=True, kw_only=True)
class RunOptions:
    """How one run goes."""

    run_id: str
    """A plain name. Not reusing one is up to the caller."""
    max_attempts: int = 3
    agent_name: str = ""
    record_times: bool = True
    """Whether each trace entry says when its step ended."""
    reference_root: str | None = None
    """What a prompt puts before the path of a reference: None is the procedure folder."""
    decision_model: DecisionModel | None = None
    """The model every Decide asks, whatever aipr.toml names; None is the one it names."""


def make(description: str, ports: MakePorts, options: MakeOptions | None = None) -> MakeResult:
    """Ask the agent for a procedure folder until it is valid. Blocking; it writes nothing."""
    return make_outcome(description, ports, options).result


def make_outcome(description: str, ports: MakePorts, options: MakeOptions | None = None) -> Outcome:
    """A make with what went back to the agent after each attempt, for aipr's own CLI: not
    public."""
    chosen = MakeOptions() if options is None else options
    _require_attempts(chosen.max_attempts)
    require_plain_run_id(chosen.make_id, "make")
    return make_folder(description, ports, chosen, _graph_of_folder)


def _graph_of_folder(folder: Path) -> JsonObject:
    """The graph of a valid folder; what makes a folder invalid is raised."""
    content = read_folder(folder)
    return graph_data(content.procedure, content.config)


def load(folder: Path) -> LoadedProcedure:
    """Read a folder. Raises ProcedureError when it is not valid, UsageError if unreadable."""
    content = read_folder(folder)
    version = read_version(folder, content)
    return LoadedProcedure(
        folder=folder,
        name=content.procedure.name,
        bundle_id=version.bundle_id,
        config_id=version.config_id,
        inputs=tuple(
            StartInput(
                name=item.name,
                type=item.type,
                labels=item.labels,
                description=item.description,
            )
            for item in content.procedure.steps[0].produces
        ),
        warnings=procedure_warnings(content.procedure),
        _content=content,
        _target=str(folder.resolve()),
    )


def graph(loaded: LoadedProcedure) -> JsonObject:
    """The flow graph of a loaded procedure as data: nodes, edges and loops."""
    content = content_of(loaded)
    return graph_data(content.procedure, content.config)


def content_of(loaded: LoadedProcedure) -> LoadedFolder:
    """What is inside a loaded procedure, for aipr's own CLI: not public."""
    return loaded._content


def _locator(loaded: LoadedProcedure, options: RunOptions) -> Callable[[str], str]:
    """How a prompt names a reference: under the reference root, or as the procedure writes it."""
    if options.reference_root is None:
        root = loaded.folder
    elif options.reference_root == "":
        return as_written
    else:
        root = Path(options.reference_root)
    return lambda path: (root / path).as_posix()


def _observer(ports: RunPorts) -> RunObserver:
    """The observer of a run: the caller's, or one that does nothing."""
    return NullObserver() if ports.observer is None else ports.observer


class _NoAgent:
    """The agent of a run given none: every Task_Agent pauses, so nothing asks it."""

    def ask(self, request: AgentRequest) -> AgentReply:
        raise AgentUnavailableError(f"no agent to ask at step {request.step}")


def _pausing(loaded: LoadedProcedure, ports: RunPorts) -> frozenset[str]:
    """The Task_Agent steps at which the run stops for an answer from outside."""
    content = content_of(loaded)
    return frozenset(
        step.name
        for step in content.procedure.steps
        if step.kind == "agent"
        and (ports.agent is None or content.config.for_step(step.name).pause)
    )


def first_pausing_step(loaded: LoadedProcedure, ports: RunPorts) -> str | None:
    """The first step, in the order of the procedure, at which a run with these ports pauses.

    For aipr's own CLI: not public.
    """
    pausing = _pausing(loaded, ports)
    return next(
        (step.name for step in content_of(loaded).procedure.steps if step.name in pausing), None
    )


def _require_pause_store(loaded: LoadedProcedure, ports: RunPorts) -> None:
    """A step that can pause needs a store that saves only a run still paused."""
    first = first_pausing_step(loaded, ports)
    if first is None or isinstance(ports.store, PauseStore):
        return
    raise UsageError(f"step {first} can pause and the store has no save_if_paused")


def _require_zone(clock: Clock) -> None:
    """A pause says when it began: refuse a clock that cannot tell before any step runs."""
    format_instant(clock.now())


def _executors(
    loaded: LoadedProcedure,
    ports: RunPorts,
    options: RunOptions,
    judges: Mapping[str, AgentPort],
) -> Mapping[KindName, Executor]:
    """The one place where the executors of a run are put together."""
    content = content_of(loaded)
    monotonic = ports.clock.monotonic
    agent = AgentExecutor(
        agent=_NoAgent() if ports.agent is None else ports.agent,
        scripts=ports.scripts,
        config=content.config,
        default_attempts=options.max_attempts,
        judges=judges.__getitem__,
        agent_name=options.agent_name,
        monotonic=monotonic,
        locate=_locator(loaded, options),
        observer=_observer(ports),
        cancellation=ports.cancellation,
    )
    script = ScriptExecutor(ports.scripts, content.procedure.requires)
    if ports.decisions is None:
        return build_registry(agent, script)
    model = options.decision_model or content.config.decision_model
    decide = DecideExecutor(ports.decisions, model, monotonic)
    return build_registry(agent, script, decide)


def aip_record(
    loaded: LoadedProcedure,
    run_file: JsonObject,
    *,
    workdir: str,
    created: datetime,
    finished: datetime,
) -> JsonObject:
    """The record of the AIP reference console for a done or failed run of this very version."""
    _require_exportable(loaded, run_file)
    meta = RecordMeta(loaded.bundle_id, loaded._target, workdir, created, finished)
    return build_record(run_file, content_of(loaded).procedure, meta)


def _require_same_bundle(loaded: LoadedProcedure, run_file: JsonObject) -> None:
    if run_file.get("bundle_id") != loaded.bundle_id:
        raise UsageError(
            f"run {run_file.get('run_id')} ran another bundle: load the version it ran"
        )


def _require_exportable(loaded: LoadedProcedure, run_file: JsonObject) -> None:
    """Refuse a run of another bundle, then one that is neither done nor failed."""
    run_id = run_file.get("run_id")
    _require_same_bundle(loaded, run_file)
    status = run_file.get("status")
    if status not in ("done", "failed"):
        raise UsageError(f"run {run_id} is {status}: only a done or failed run can be exported")


def _require_attempts(max_attempts: object) -> None:
    if isinstance(max_attempts, bool) or not isinstance(max_attempts, int) or max_attempts < 1:
        raise UsageError("max_attempts must be at least 1")


def _require_decision_model(model: DecisionModel | None) -> None:
    """A model given for the run is held to what aipr.toml asks of one."""
    if model is None:
        return
    if not isinstance(model, DecisionModel) or not all(
        isinstance(each, str) and each for each in (model.url, model.model)
    ):
        raise UsageError("decision_model must be a DecisionModel with a url and a model")


def _judged_steps(loaded: LoadedProcedure) -> list[tuple[str, str]]:
    """The steps with a judge, each a (name, judge text) pair."""
    steps = content_of(loaded).config.steps
    return [(name, settings.judge) for name, settings in steps if settings.judge]


def _require_judge_for(loaded: LoadedProcedure, ports: RunPorts) -> None:
    """A configured judge is never skipped: a caller that cannot build one is refused."""
    judged = _judged_steps(loaded)
    if judged and ports.judge_for is None:
        raise UsageError(f"step {judged[0][0]} has a judge and the run has no judge_for")


def _judges(loaded: LoadedProcedure, ports: RunPorts) -> Mapping[str, AgentPort]:
    """Every judge of the run by its text, built before the run so none is missed halfway."""
    if ports.judge_for is None:  # _require_judge_for has refused a run that needs one
        return {}
    built: dict[str, AgentPort] = {}
    for name, text in _judged_steps(loaded):
        if text in built:
            continue
        judge = ports.judge_for(text)
        if judge is None:
            raise UsageError(f"step {name} has a judge and judge_for gave none")
        built[text] = judge
    return built


def _require_object(what: str, given: object) -> None:
    if not isinstance(given, dict) or not all(isinstance(name, str) for name in given):
        raise UsageError(f"{what} must be a JSON object")


def _require_json(what: str, given: JsonObject) -> None:
    """The run file is JSON: refuse a value it could not hold as it was given."""
    for name, value in given.items():
        if not is_json(value):
            raise UsageError(f"{what} {name} is not JSON")


def _require_decisions(loaded: LoadedProcedure, ports: RunPorts) -> None:
    """A Decide cannot be asked without a decision port: refuse before anything is saved."""
    if ports.decisions is not None:
        return
    for step in content_of(loaded).procedure.steps:
        if step.kind == "decide":
            raise UsageError(f"step {step.name} is a decision and the run has no decisions port")


def _require_startable(loaded: LoadedProcedure, ports: RunPorts, options: RunOptions) -> None:
    """What run and resume refuse first, whatever they are given to go on with."""
    require_plain_run_id(options.run_id)
    _require_attempts(options.max_attempts)
    _require_decision_model(options.decision_model)
    _require_judge_for(loaded, ports)
    _require_decisions(loaded, ports)
    _require_pause_store(loaded, ports)
    if _pausing(loaded, ports):
        _require_zone(ports.clock)


def run(
    loaded: LoadedProcedure, inputs: JsonObject, ports: RunPorts, options: RunOptions
) -> RunResult:
    """Run to the end, blocking. A run that fails is a RunResult."""
    _require_startable(loaded, ports, options)
    procedure = content_of(loaded).procedure
    _require_object("inputs", inputs)
    refuse_bad_inputs(procedure.steps[0], inputs)
    _require_json("input", inputs)
    return run_procedure(procedure, inputs, *_run_parts(loaded, ports, options))


def _run_parts(
    loaded: LoadedProcedure, ports: RunPorts, options: RunOptions
) -> tuple[Mapping[KindName, Executor], RunStore, RunIdentity, Clocks]:
    """What the runner needs besides the procedure; the judges are built after every refusal."""
    judges = _judges(loaded, ports)
    return (
        _executors(loaded, ports, options, judges),
        ports.store,
        _identity(loaded, ports, options),
        _clocks(ports, options),
    )


def _identity(loaded: LoadedProcedure, ports: RunPorts, options: RunOptions) -> RunIdentity:
    return RunIdentity(
        options.run_id,
        RunVersion(loaded.bundle_id, loaded.config_id),
        _observer(ports),
        ports.cancellation,
        _pausing(loaded, ports),
    )


def _clocks(ports: RunPorts, options: RunOptions) -> Clocks:
    clock = ports.clock

    def instant() -> str:
        return format_instant(clock.now())

    return Clocks(instant if options.record_times else None, clock.monotonic, instant)


def _require_run_file_of(run_file: JsonObject, options: RunOptions) -> None:
    if run_file.get("run_id") != options.run_id:
        raise UsageError(f"the run file is of run {run_file.get('run_id')}, not {options.run_id}")


def _require_resumable_status(run_file: JsonObject, interrupted: bool) -> None:
    """Only a run that stopped has somewhere to go on from, and only the caller knows whether
    one that says it is running was cut."""
    run_id, status = run_file.get("run_id"), run_file.get("status")
    pause = run_file.get("pause")
    if status == "paused" and isinstance(pause, dict):
        where = pause.get("step")
        raise UsageError(f"run {run_id} is paused at {where}: give its answers, or cancel it")
    if status == "running" and interrupted:
        return
    if status not in ("failed", "cancelled"):
        cut = "; if its process died, resume it as interrupted" if status == "running" else ""
        raise UsageError(
            f"run {run_id} is {status}: only a failed or cancelled run can be resumed{cut}"
        )
    failure = run_file.get("failure")
    if isinstance(failure, dict) and "loop" in failure:
        raise UsageError(
            f"run {run_id} failed at loop {failure['loop']}, not at a step: "
            "there is no step to run again"
        )


def _read_resumption(procedure: Procedure, run_file: JsonObject) -> Resumption | None:
    """What the run takes from its run file, copied; None if it does not say where it stopped."""
    position = read_position(run_file.get("position"), procedure)
    state, trace = run_file.get("state"), run_file.get("trace")
    if position is None or not isinstance(state, dict) or not isinstance(trace, list):
        return None
    if position.next is not None and run_file.get("status") != "running":
        return None  # a run that stopped names the step it is to run, never one that ended
    entry: JsonObject = {
        "entries": len(trace),
        "status": run_file.get("status"),
        "config_id": run_file.get("config_id"),
    }
    failure = run_file.get("failure")
    if isinstance(failure, dict):
        entry["failure"] = failure
    earlier = run_file.get("resumes")
    resumes: list[JsonValue] = [*earlier, entry] if isinstance(earlier, list) else [entry]
    return deepcopy(Resumption(position, state, trace, resumes))


def _resumption(procedure: Procedure, run_file: JsonObject) -> Resumption:
    try:
        found = _read_resumption(procedure, run_file)
    except RecursionError:  # a damaged run file can nest deeper than a copy can go
        found = None
    if found is None:
        raise UsageError(
            f"run {run_file.get('run_id')} cannot be resumed: "
            "its run file does not say where it stopped"
        )
    return found


def _require_open_pause(run_file: JsonObject, answers: PauseAnswers) -> PausedAt:
    """The pause the answers are for: the run must be paused, and at that very pause."""
    run_id, status = run_file.get("run_id"), run_file.get("status")
    if status != "paused":
        raise UsageError(f"run {run_id} is {status}: only a paused run takes answers")
    pause = read_pause(run_file.get("pause"))
    if pause is None:
        raise UsageError(f"run {run_id} cannot be resumed: its run file does not say its pause")
    if pause.id != answers.pause_id:
        raise UsageError(f"run {run_id} is at pause {pause.id}, not {answers.pause_id}")
    return pause


def _require_answers(answers: PauseAnswers) -> None:
    """Refuse answers the run file could not hold as they were given, as with inputs."""
    if isinstance(answers.pause_id, bool) or not isinstance(answers.pause_id, int):
        raise UsageError("pause_id must be a whole number")
    if answers.answered_by is not None and not isinstance(answers.answered_by, str):
        raise UsageError("answered_by must be text")
    _require_object("answers", answers.answers)
    _require_json("answer", answers.answers)


def _resume_answered(
    loaded: LoadedProcedure,
    run_file: JsonObject,
    ports: RunPorts,
    options: RunOptions,
    answers: PauseAnswers,
) -> RunResult:
    """Check the answers to the pause of a run, save them and go on from there."""
    _require_answers(answers)
    _require_zone(ports.clock)
    pause = _require_open_pause(run_file, answers)
    if not isinstance(ports.store, PauseStore):
        raise UsageError(f"step {pause.step} is paused and the store has no save_if_paused")
    content = content_of(loaded)
    procedure = content.procedure
    resumption = _resumption(procedure, run_file)
    step = procedure.step(pause.step)
    judges = _judges(loaded, ports)
    settings = content.config.for_step(step.name)
    judge = judges.get(settings.judge) if settings.judge else None
    gates = AnswerGates(ports.scripts, settings, options.run_id, judge)
    by_task = answers_by_task(pause, answers.answers)
    began = ports.clock.monotonic()
    checked = check_answers(step, pause, by_task, gates)
    seconds = round(ports.clock.monotonic() - began, 3)
    now = ports.clock.now()
    stamp = format_instant(now) if options.record_times else None
    arrival = Arrival(answers.answered_by, now, seconds, stamp)
    accepted = accepted_answers(step, pause, by_task, checked, arrival)
    answering = Answering(pause.id, accepted.entries, accepted.given, ports.store)
    return resume_procedure(
        procedure, replace(resumption, answering=answering), *_run_parts(loaded, ports, options)
    )


def cancel(run_file: JsonObject, store: RunStore) -> RunResult:
    """Cancel a paused run from outside; a late answer to its pause is then refused.

    The run file keeps its position, so resuming the cancelled run asks again.
    """
    run_id, status = run_file.get("run_id"), run_file.get("status")
    require_plain_run_id(run_id)
    if status != "paused":
        raise UsageError(f"run {run_id} is {status}: only a paused run can be cancelled")
    pause = read_pause(run_file.get("pause"))
    if pause is None:
        raise UsageError(f"run {run_id} cannot be cancelled: its run file does not say its pause")
    if not isinstance(store, PauseStore):
        raise UsageError(f"step {pause.step} is paused and the store has no save_if_paused")
    try:
        copied = deepcopy(run_file)
    except RecursionError as error:  # a damaged run file can nest deeper than a copy can go
        raise UsageError(f"run {run_id} cannot be cancelled: its run file is too deep") from error
    record = {key: value for key, value in copied.items() if key != "pause"}
    record |= {"status": "cancelled", "done": False}
    if not store.save_if_paused(str(run_id), record, pause.id):
        raise pause_is_over(str(run_id), pause.id)
    return RunResult(run_id=str(run_id), status="cancelled")


def resume(
    loaded: LoadedProcedure,
    run_file: JsonObject,
    ports: RunPorts,
    options: RunOptions,
    answers: PauseAnswers | None = None,
    *,
    interrupted: bool = False,
) -> RunResult:
    """Run again the step a failed or cancelled run stopped at, and go on to the end.

    `interrupted` says that nothing runs a run whose file says `running`: it goes on from its
    last save. Blocking, as run is. The run file is not changed: what the run needs is copied.
    """
    _require_startable(loaded, ports, options)
    _require_run_file_of(run_file, options)
    _require_same_bundle(loaded, run_file)
    if answers is not None:
        return _resume_answered(loaded, run_file, ports, options, answers)
    _require_resumable_status(run_file, interrupted)
    procedure = content_of(loaded).procedure
    resumption = _resumption(procedure, run_file)
    start = procedure.steps[0]
    at = resumption.position
    if at.step == start.name and at.next is None:  # its inputs are still to be checked, as in run
        refuse_bad_inputs(start, resumption.state)
    return resume_procedure(procedure, resumption, *_run_parts(loaded, ports, options))
