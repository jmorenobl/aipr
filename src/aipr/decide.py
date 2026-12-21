"""The Decide executor: builds the decision model's request and reads its answers."""

import json
from collections.abc import Callable
from dataclasses import dataclass
from http import HTTPStatus

from aipr.errors import StepFailedError
from aipr.executors import StepOutcome, no_clock, read_state
from aipr.jsonio import as_number, parse_object
from aipr.model import DecisionModelConfig, JsonObject, JsonValue, Question, Step, StepContext
from aipr.ports import DecisionPort
from aipr.templates import fill_paths

NOUL_TRUE_FROM = 0.5
"""A noul probability from here up answers true."""


_WIRE_TYPES = {"true_or_false": "noul", "choice": "choice", "score": "score"}
"""The type name each question type goes by on the wire."""


def _render(value: JsonValue) -> str:
    return value if isinstance(value, str) else json.dumps(value)


def _question_body(question: Question, step: Step, state: JsonObject) -> JsonObject:
    criteria = dict(question.criteria)
    body: JsonObject = {
        "type": _WIRE_TYPES[question.type],
        "instructions": fill_paths(question.instruction, state, dict(step.assets)),
    }
    if question.type == "score":
        body["criteria"] = [criteria.get(label, label) for label in question.labels]
    elif question.type == "choice":
        body["criteria"] = {label: criteria.get(label, label) for label in question.labels}
    elif criteria:
        body["criteria"] = dict[str, JsonValue](criteria)
    return body


def build_request(
    step: Step,
    state: JsonObject,
    model: str,
    history: tuple[JsonObject, ...] | None = None,
) -> JsonObject:
    """The body posted to the decision model; the run so far goes inside `state`."""
    questions: JsonObject = {
        item.name: _question_body(item, step, state) for item in step.questions
    }
    reads = read_state(step, state)
    if history is None:
        return {"model": model, "state": reads, "questions": questions}
    sent: JsonObject = {"state": reads, "history": list[JsonValue](history)}
    return {"model": model, "state": sent, "questions": questions}


def _noul_answer(raw: JsonObject) -> JsonObject | None:
    probability = as_number(raw.get("noul"))
    if raw.get("type") != "noul" or probability is None:
        return None
    if not 0 <= probability <= 1:
        return None
    return {
        "value": probability >= NOUL_TRUE_FROM,
        "confidence": round(abs(2 * probability - 1), 6),
        "noul": probability,
    }


def _is_chance(value: JsonValue) -> bool:
    number = as_number(value)
    return number is not None and 0 <= number <= 1


def _choice_answer(raw: JsonObject) -> JsonObject | None:
    if raw.get("type") != "choice" or not isinstance(raw.get("choice"), str):
        return None
    probabilities = raw.get("probabilities")
    if not _is_chance(raw.get("confidence")) or not isinstance(probabilities, dict):
        return None
    if not all(_is_chance(chance) for chance in probabilities.values()):
        return None
    return {
        "value": raw["choice"],
        "confidence": raw["confidence"],
        "probabilities": raw["probabilities"],
    }


def _level_chances(raw: JsonObject, count: int) -> tuple[JsonObject, list[float]] | None:
    """The probabilities of levels "0" to "count-1", when each one is a number."""
    levels = raw.get("probabilities")
    if not isinstance(levels, dict) or set(levels) != {str(n) for n in range(count)}:
        return None
    chances = [as_number(levels[str(n)]) for n in range(count)]
    numbers = [chance for chance in chances if chance is not None]
    return (levels, numbers) if len(numbers) == count else None


def _score_answer(raw: JsonObject, labels: tuple[str, ...]) -> JsonObject | None:
    """A score answer: levels are numbered from 0 and the likeliest label is the value."""
    if raw.get("type") != "score":
        return None
    if as_number(raw.get("score")) is None or as_number(raw.get("confidence")) is None:
        return None
    found = _level_chances(raw, len(labels))
    if found is None:
        return None
    levels, chances = found
    best = max(range(len(labels)), key=lambda n: (chances[n], -n))
    return {
        "value": labels[best],
        "confidence": raw["confidence"],
        "score": raw["score"],
        "probabilities": {label: levels[str(n)] for n, label in enumerate(labels)},
    }


type _AnswerReader = Callable[[JsonObject, tuple[str, ...]], JsonObject | None]

_READERS: dict[str, _AnswerReader] = {
    "true_or_false": lambda raw, _labels: _noul_answer(raw),
    "choice": lambda raw, _labels: _choice_answer(raw),
    "score": _score_answer,
}
"""How the model's answer to a question of each type becomes the stored answer."""


def _read_answer(question: Question, answers: JsonObject) -> JsonObject:
    """The stored answer to one question; the reason it fails otherwise."""
    raw = answers.get(question.name)
    if raw is None:
        raise ValueError(f"no answer to {question.name}")
    kind = _WIRE_TYPES[question.type]
    kept = _READERS[question.type](raw, question.labels) if isinstance(raw, dict) else None
    if kept is None:
        raise ValueError(f"{question.name}: not a {kind} answer")
    if question.type == "choice" and kept["value"] not in question.labels:
        raise ValueError(
            f"{question.name}: {kept['value']!r} is not one of the labels {list(question.labels)}"
        )
    return kept


def _reject_unasked(step: Step, answers: JsonObject) -> None:
    asked = {item.name for item in step.questions}
    for name in answers:
        if name not in asked:
            raise ValueError(f"{name} is not a question of {step.name}")


@dataclass(frozen=True)
class DecideExecutor:
    """Asks the decision model once and writes its answers as one key."""

    port: DecisionPort
    model: DecisionModelConfig | None
    monotonic: Callable[[], float] = no_clock

    def __call__(
        self, step: Step, state: JsonObject, context: StepContext | None = None, /
    ) -> StepOutcome:
        history = context.history if context is not None else None
        model = self.model
        if model is None:
            raise StepFailedError(
                step.name,
                f"no_decision_model: {step.name} is a decision and no decision model is "
                "configured; set decision_model in aipr.toml",
                code="no_decision_model",
            )
        asked_at = self.monotonic()
        request = build_request(step, state, model.model, history)
        reply = self.port.post(model.url, request)
        model_seconds = round(self.monotonic() - asked_at, 3)
        answers, answered = _read_reply(model, step, reply.status, reply.text)
        try:
            stored = {item.name: _read_answer(item, answers) for item in step.questions}
            _reject_unasked(step, answers)
        except ValueError as error:
            raise StepFailedError(step.name, str(error), code="invalid_output") from error
        answered_by: JsonObject = {
            "model": answered if isinstance(answered, str) else model.model,
            "endpoint": model.url,
        }
        return StepOutcome(
            {step.produces[0].name: dict[str, JsonValue](stored)},
            step.next_step,
            extra={
                "answered_by": answered_by,
                "model_seconds": model_seconds,
                "history_sent": history is not None,
            },
        )


def _failure(model: DecisionModelConfig, step: Step, cause: str) -> StepFailedError:
    return StepFailedError(
        step.name,
        f"decision_model_failed: the decision model {model.model} at "
        f"{model.url} failed on {step.name}: {cause}",
        code="decision_model_failed",
    )


def _read_reply(
    model: DecisionModelConfig, step: Step, status: int | None, text: str
) -> tuple[JsonObject, JsonValue]:
    """The answers of a successful reply and the model it names; a failure otherwise."""
    if status is None:
        raise _failure(model, step, f"unreachable: {text}")
    if status != HTTPStatus.OK:
        raise _failure(model, step, f"HTTP {status}: {_error_text(text)}")
    reply = parse_object(text)
    if reply is None:
        raise _failure(model, step, "the reply is not a JSON object")
    answers = reply.get("answers")
    if not isinstance(answers, dict):
        raise _failure(model, step, "the reply has no answers")
    return answers, reply.get("model")


def _error_text(text: str) -> str:
    body = parse_object(text)
    if body is not None and "error" in body:
        return _render(body["error"])
    return text
