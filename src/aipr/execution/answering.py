"""The answers to a pause: checked whole by the gates of their step, then made trace entries."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime

from aipr.errors import AnswerProblem, AnswersRefusedError
from aipr.execution.agent_step import AttemptJudge, attempt_entry
from aipr.execution.executors import kept_answers
from aipr.execution.gates import Gate, GateName, checks_gate, judge_gate, type_gate, value_only_gate
from aipr.jsonio import as_count
from aipr.model import Field, JsonObject, JsonValue, Step, StepConfig
from aipr.ports import AgentPort, AgentRequest, LoopPosition, Reference, ScriptPort
from aipr.runs.objectlist import read_objects
from aipr.runs.position import GivenAnswer

type Passes = tuple[tuple[str, int], ...]
"""Each loop around a task and its pass from 1, outermost first."""


@dataclass(frozen=True)
class PausedTask:
    """One task of a pause, as the run file holds it."""

    index: int
    state: JsonObject
    passes: Passes
    prompt: str
    references: tuple[Reference, ...]


@dataclass(frozen=True)
class PausedAt:
    """A pause, as the run file holds it."""

    id: int
    step: str
    since: str
    tasks: tuple[PausedTask, ...]


def _read_pass(held: JsonObject) -> tuple[str, int] | None:
    name, number = held.get("loop"), as_count(held.get("pass"))
    if not isinstance(name, str) or number is None:
        return None
    return name, number + 1  # a pause counts its passes from 0, a trace from 1


def _read_reference(held: JsonObject) -> Reference | None:
    path, description = held.get("path"), held.get("description")
    if not isinstance(path, str) or not isinstance(description, str):
        return None
    return Reference(path=path, description=description)


def _read_task(held: JsonObject) -> PausedTask | None:
    index, state, prompt = as_count(held.get("index")), held.get("state"), held.get("prompt")
    passes = read_objects(held.get("passes"), _read_pass)
    references = read_objects(held.get("references"), _read_reference)
    if index is None or not isinstance(state, dict) or not isinstance(prompt, str):
        return None
    if passes is None or references is None:
        return None
    return PausedTask(index, state, passes, prompt, references)


def _read_tasks(raw: JsonValue) -> tuple[PausedTask, ...] | None:
    found = read_objects(raw, _read_task)
    if found is None or [each.index for each in found] != list(range(len(found))):
        return None
    return found


def read_pause(raw: JsonValue) -> PausedAt | None:
    """The pause a run file holds, or None if it is not one."""
    held = raw if isinstance(raw, dict) else {}
    number, step, since = held.get("id"), held.get("step"), held.get("since")
    tasks = _read_tasks(held.get("tasks"))
    if not isinstance(number, int) or not isinstance(step, str) or not isinstance(since, str):
        return None
    return None if tasks is None else PausedAt(number, step, since, tasks)


def _is_index(key: str) -> bool:
    return key.isascii() and key.isdigit() and (key == "0" or not key.startswith("0"))


def answers_by_task(pause: PausedAt, answers: JsonObject) -> dict[int, JsonObject]:
    """The answer of each task: by index when every key is one and every value an object, else
    the answer of the only task; several tasks are refused."""
    objects = {key: value for key, value in answers.items() if isinstance(value, dict)}
    if answers and len(objects) == len(answers) and all(_is_index(key) for key in answers):
        return {int(key): value for key, value in objects.items()}
    if len(pause.tasks) != 1:
        message = f"pause {pause.id} has {len(pause.tasks)} tasks: give the answers by task"
        raise AnswersRefusedError(pause.id, (AnswerProblem(0, None, "type", message),))
    return {0: answers}


def _key_problem(field: Field, state: JsonObject, answer: JsonObject) -> str | None:
    """Why the answer of one key is refused: its value first, then the fields beside it."""
    gates: list[Gate] = [type_gate([field]), value_only_gate([field])]
    reasons = (gate(state, answer) for gate in gates)
    return next((reason for reason in reasons if reason), None)


def _task_problems(task: PausedTask, step: Step, answer: JsonObject) -> list[AnswerProblem]:
    """The faults of one answer in the order of Produce, then the keys that were not asked for."""
    found: list[AnswerProblem] = []
    for field in step.produces:
        reason = _key_problem(field, task.state, answer)
        if reason is not None:
            found.append(AnswerProblem(task.index, field.name, "type", reason))
    asked = {field.name for field in step.produces}
    found.extend(
        AnswerProblem(task.index, key, "type", f"{key}: not a key of this answer")
        for key in answer
        if key not in asked
    )
    return found


def shape_problems(
    step: Step, pause: PausedAt, answers: Mapping[int, JsonObject]
) -> list[AnswerProblem]:
    """Every fault of the answers, as inputs are checked, task by task; then the tasks not asked."""
    found: list[AnswerProblem] = []
    for task in pause.tasks:
        answer = answers.get(task.index)
        if answer is None:
            found.append(AnswerProblem(task.index, None, "type", "no answer"))
        else:
            found.extend(_task_problems(task, step, answer))
    known = {task.index for task in pause.tasks}
    found.extend(
        AnswerProblem(index, None, "type", "there is no such task")
        for index in sorted(answers)
        if index not in known
    )
    return found


@dataclass(frozen=True)
class AnswerGates:
    """What the answers go through after their shape: the checks, then the judge if there is one."""

    scripts: ScriptPort
    settings: StepConfig
    run_id: str
    judge: AgentPort | None = None


type Outputs = Sequence[tuple[PausedTask, JsonObject]]
"""Each task with the answer the gates see: what it gave, and the keys as the step keeps them."""


def _gate_problems(name: GateName, gate: Gate, outputs: Outputs) -> list[AnswerProblem]:
    reasons = ((task, gate(task.state, output)) for task, output in outputs)
    return [AnswerProblem(task.index, None, name, reason) for task, reason in reasons if reason]


@dataclass(frozen=True)
class Checked:
    """An answer that every gate let through: what the step keeps, and the judge it had."""

    kept: JsonObject
    judge: AttemptJudge | None = None


def _attempt_judge(
    gates: AnswerGates, judge: AgentPort, step: Step, task: PausedTask
) -> AttemptJudge:
    """The judge of the step as it judges one task: it is told the loops the task is in."""
    asked = AgentRequest(
        prompt="",
        run_id=gates.run_id,
        step=step.name,
        attempt=1,
        passes=tuple(LoopPosition(loop=name, number=number) for name, number in task.passes),
    )
    return AttemptJudge(judge, asked)


def _judge_problems(
    gates: AnswerGates, judges: Mapping[int, AttemptJudge], outputs: Outputs
) -> list[AnswerProblem]:
    found: list[AnswerProblem] = []
    for task, output in outputs:
        gate = judge_gate(judges[task.index], gates.settings.criteria)
        found.extend(_gate_problems("judge", gate, [(task, output)]))
    return found


def check_answers(
    step: Step, pause: PausedAt, answers: Mapping[int, JsonObject], gates: AnswerGates
) -> dict[int, Checked]:
    """The answer of every task as the step keeps it, or AnswersRefusedError with every fault.

    The checks of all the tasks run only if every answer has its shape, and the judge only if
    every check passes. An unavailable judge raises AgentUnavailableError: the pause stands.
    """
    problems = shape_problems(step, pause, answers)
    if problems:
        raise AnswersRefusedError(pause.id, tuple(problems))
    kept = {task.index: kept_answers(step, answers[task.index]) for task in pause.tasks}
    outputs = [(task, {**answers[task.index], **kept[task.index]}) for task in pause.tasks]
    problems = _gate_problems("check", checks_gate(gates.scripts, gates.settings.checks), outputs)
    judges: dict[int, AttemptJudge] = {}
    if not problems and gates.judge is not None:
        judges = {
            task.index: _attempt_judge(gates, gates.judge, step, task) for task in pause.tasks
        }
        problems = _judge_problems(gates, judges, outputs)
    if problems:
        raise AnswersRefusedError(pause.id, tuple(problems))
    return {index: Checked(each, judges.get(index)) for index, each in kept.items()}


def waited_seconds(since: str, now: datetime) -> float:
    """Seconds from the instant a pause began to `now`; 0 if the clock went back or is damaged."""
    try:
        waited = now - datetime.fromisoformat(since)
    except (ValueError, TypeError):  # not a time, or one with no zone
        return 0.0
    return max(0.0, round(waited.total_seconds(), 3))


@dataclass(frozen=True)
class Arrival:
    """How the answers came: who gave them, when, and how long their gates took."""

    answered_by: str | None
    now: datetime
    seconds: float
    stamp: str | None
    """When the entries are dated, or None if the run does not record times."""


@dataclass(frozen=True)
class Accepted:
    """What accepted answers come to: a trace entry and a given answer for each task."""

    entries: list[JsonValue]
    given: tuple[GivenAnswer, ...]


def _marks(task: PausedTask) -> JsonObject:
    """The pass of the innermost loop and of each loop around, as a trace counts them."""
    if not task.passes:
        return {}
    listed: list[JsonValue] = [{"loop": name, "pass": number} for name, number in task.passes]
    return {"pass": task.passes[-1][1], "passes": listed}


def _entry(
    step: Step,
    pause: PausedAt,
    task: PausedTask,
    answer: JsonObject,
    checked: Checked,
    arrival: Arrival,
) -> JsonObject:
    """The trace entry of one task: as the entry of an agent step that was asked and accepted."""
    entry: JsonObject = {
        "step": step.name,
        "kind": step.kind,
        "status": "ok",
        "attempts": 1,
        **_marks(task),
        "log": [attempt_entry(answer, None, judge=checked.judge)],
        "answered_by": {"agent": arrival.answered_by, "session": None},
        "prompt": task.prompt,
        "references": [
            {"path": each.path, "description": each.description} for each in task.references
        ],
        "input": task.state,
        "seconds": arrival.seconds,
        "waited_seconds": waited_seconds(pause.since, arrival.now),
        "pause": pause.id,
        "result": checked.kept,
    }
    if arrival.stamp is not None:
        entry["at"] = arrival.stamp
    return entry


def accepted_answers(
    step: Step,
    pause: PausedAt,
    answers: Mapping[int, JsonObject],
    checked: Mapping[int, Checked],
    arrival: Arrival,
) -> Accepted:
    """The trace entry and the given answer of each task; `answers` are as they arrived."""
    entries: list[JsonValue] = []
    given: list[GivenAnswer] = []
    for task in pause.tasks:
        passed = checked[task.index]
        entries.append(_entry(step, pause, task, answers[task.index], passed, arrival))
        given.append(GivenAnswer(step.name, task.passes, passed.kept))
    return Accepted(entries, tuple(given))
