"""Gates an agent answer must pass, run as a chain: type check first, then the checks."""

import json
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from typing import Literal

from aipr.errors import AgentUnavailableError, JudgeUnavailableError
from aipr.jsonio import answer_value, as_number, as_probability, parse_agent_answer
from aipr.model import ANSWER_TYPES, LABELED_TYPES, Field, JsonObject, JsonValue
from aipr.ports import PromptPort, ScriptPort

type Gate = Callable[[JsonObject, JsonObject], str | None]
"""Takes (state, output) and returns a rejection reason, or None when it passes."""

type GateName = Literal["type", "check", "judge"]


@dataclass(frozen=True)
class Rejection:
    """Why an answer was turned back, and which gate turned it back."""

    gate: GateName
    reason: str


type NamedGate = tuple[GateName, Gate]


def _is_boolean(value: JsonValue) -> bool:
    return isinstance(value, bool)


def _is_integer(value: JsonValue) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _is_number(value: JsonValue) -> bool:
    return as_number(value) is not None


def _is_list(value: JsonValue) -> bool:
    return isinstance(value, list)


_TYPES: dict[str, Callable[[JsonValue], bool]] = {
    "string": lambda value: isinstance(value, str),
    "integer": _is_integer,
    "float": _is_number,
    "number": _is_number,
    "boolean": _is_boolean,
    "true_or_false": _is_boolean,
    "list": _is_list,
    "array": _is_list,
    "object": lambda value: isinstance(value, dict),
}


def mistyped(field: Field, value: JsonValue) -> str | None:
    """Why the value does not fit the declared type of the field, or None when it does.

    A labelled field that carries no labels, as in a typed Read, has no labels to check.
    """
    if field.type in ANSWER_TYPES:
        value = answer_value(value)
    if field.type in LABELED_TYPES and field.labels and value not in field.labels:
        return f"{field.name}: {value!r} is not one of the labels {list(field.labels)}"
    accepts = _TYPES.get(field.type)
    if accepts is not None and not accepts(value):
        return f"{field.name}: {value!r} is not of type {field.type}"
    return None


def _reject_field(field: Field, output: JsonObject) -> str | None:
    if field.name not in output:
        return f"{field.name}: missing from the answer"
    return mistyped(field, output[field.name])


_ANSWER_FIELDS: dict[str, tuple[str, ...]] = {
    "true_or_false": ("value", "confidence", "noul"),
    "choice": ("value", "confidence", "probabilities"),
    "score": ("value", "confidence", "score", "probabilities"),
}
"""The fields an answer object of each type may carry where a script or the runtime writes it."""

_VALUE_ONLY: dict[str, tuple[str, ...]] = dict.fromkeys(ANSWER_TYPES, ("value",))
"""An agent's answer object carries only its value."""


def _extra_field(
    fields: Sequence[Field], output: JsonObject, allowed: dict[str, tuple[str, ...]]
) -> str | None:
    """The rejection for the first answer-object field that `allowed` does not list for its type."""
    for field in fields:
        value = output.get(field.name)
        names = allowed.get(field.type)
        if names is None or not isinstance(value, dict):
            continue
        extra = next((name for name in value if name not in names), None)
        if extra is not None:
            return f"{field.name}: unexpected field {extra!r}"
    return None


def unexpected_field(fields: Sequence[Field], output: JsonObject) -> str | None:
    """The rejection for the first answer-object field its type does not have."""
    return _extra_field(fields, output, _ANSWER_FIELDS)


def _range_rejection(name: str, answer: JsonObject) -> str | None:
    """Why a field of the answer object is not a number from 0 to 1, or None.

    A field that is null counts as absent, as in the reference's `conforms`.
    """
    for field in ("confidence", "noul"):
        value = answer.get(field)
        if value is not None and as_probability(value) is None:
            return f"{name}: the {field} {value!r} is not a number from 0 to 1"
    probabilities = answer.get("probabilities")
    if probabilities is not None and not (
        isinstance(probabilities, dict)
        and all(as_probability(p) is not None for p in probabilities.values())
    ):
        return f"{name}: the probabilities are not numbers from 0 to 1"
    return None


def out_of_range(fields: Sequence[Field], output: JsonObject) -> str | None:
    """The rejection for the first answer object whose confidence, noul or probabilities
    are not numbers from 0 to 1."""
    for field in fields:
        value = output.get(field.name)
        if field.type in ANSWER_TYPES and isinstance(value, dict):
            reason = _range_rejection(field.name, value)
            if reason:
                return reason
    return None


def value_only_gate(fields: Sequence[Field]) -> Gate:
    """An agent's answer object carries only its value."""

    def gate(_state: JsonObject, output: JsonObject) -> str | None:
        return _extra_field(fields, output, _VALUE_ONLY)

    return gate


def type_gate(fields: Sequence[Field]) -> Gate:
    """Every produced key is present with the declared type or label."""

    def gate(_state: JsonObject, output: JsonObject) -> str | None:
        reasons = (_reject_field(field, output) for field in fields)
        return next((reason for reason in reasons if reason), None)

    return gate


def shape_gates(fields: Sequence[Field]) -> list[Gate]:
    """The gates an answer given as input or by an agent passes: type, then value-only answers."""
    return [type_gate(fields), value_only_gate(fields)]


def type_gates(fields: Sequence[Field]) -> list[NamedGate]:
    """The shape gates of an agent's answer, each named as a type gate."""
    return [("type", gate) for gate in shape_gates(fields)]


def script_shape_gates(fields: Sequence[Field]) -> list[Gate]:
    """The gates a script's kept output passes: type, then answer fields, then their ranges."""
    return [
        type_gate(fields),
        lambda _state, output: unexpected_field(fields, output),
        lambda _state, output: out_of_range(fields, output),
    ]


def checks_gate(scripts: ScriptPort, checks: Sequence[str]) -> Gate:
    """Every check script exits 0; its printed text is the reason when it does not."""

    def gate(state: JsonObject, output: JsonObject) -> str | None:
        payload: JsonObject = {"state": state, "output": output}
        for check in checks:
            result = scripts.run(check, payload)
            if not result.ok:
                return result.output.strip() or f"{check} failed"
        return None

    return gate


def judge_gate(judge: PromptPort, criteria: str) -> Gate:
    """The judge accepts the answer against the criteria; it runs after the checks."""

    def gate(state: JsonObject, output: JsonObject) -> str | None:
        prompt = "\n".join(
            [
                "Judge whether the answer meets the criteria.",
                f"Criteria: {criteria}",
                f"State: {json.dumps(state, sort_keys=True)}",
                f"Answer: {json.dumps(output, sort_keys=True)}",
                'Reply with one JSON object: {"pass": true or false, "reason": "..."}',
            ]
        )
        try:
            reply = judge.ask(prompt)
        except AgentUnavailableError as error:
            raise JudgeUnavailableError(error.cause, role="judge") from error
        verdict = parse_agent_answer(reply)
        if verdict is None:
            return "the judge answer is not a JSON object"
        if verdict.get("pass") is True:
            return None
        return str(verdict.get("reason") or "the judge rejected the answer")

    return gate


def run_gates(gates: Sequence[Gate], state: JsonObject, output: JsonObject) -> str | None:
    """The first rejection reason in order; later gates do not run once one rejects."""
    rejection = run_named_gates([("type", gate) for gate in gates], state, output)
    return None if rejection is None else rejection.reason


def run_named_gates(
    gates: Sequence[NamedGate], state: JsonObject, output: JsonObject
) -> Rejection | None:
    """The first rejection in order, with the gate that made it."""
    for name, gate in gates:
        reason = gate(state, output)
        if reason:
            return Rejection(name, reason)
    return None
