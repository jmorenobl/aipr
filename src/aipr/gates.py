"""Gates an agent answer must pass, run as a chain: type check first, then the checks."""

from collections.abc import Callable, Sequence

from aipr.model import Field, JsonObject, JsonValue
from aipr.ports import ScriptPort

type Gate = Callable[[JsonObject, JsonObject], str | None]
"""Takes (state, output) and returns a rejection reason, or None when it passes."""

_TYPES: dict[str, Callable[[JsonValue], bool]] = {
    "string": lambda value: isinstance(value, str),
    "integer": lambda value: isinstance(value, int) and not isinstance(value, bool),
    "number": lambda value: isinstance(value, int | float) and not isinstance(value, bool),
    "true_or_false": lambda value: isinstance(value, bool),
}


def _reject_field(field: Field, output: JsonObject) -> str | None:
    if field.name not in output:
        return f"{field.name}: missing from the answer"
    value = output[field.name]
    if field.type == "choice" and value not in field.labels:
        return f"{field.name}: {value!r} is not one of the labels {list(field.labels)}"
    accepts = _TYPES.get(field.type)
    if accepts is not None and not accepts(value):
        return f"{field.name}: {value!r} is not of type {field.type}"
    return None


def type_gate(fields: Sequence[Field]) -> Gate:
    """Every produced key is present with the declared type or label."""

    def gate(_state: JsonObject, output: JsonObject) -> str | None:
        reasons = (_reject_field(field, output) for field in fields)
        return next((reason for reason in reasons if reason), None)

    return gate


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


def run_gates(gates: Sequence[Gate], state: JsonObject, output: JsonObject) -> str | None:
    """The first rejection reason in order; later gates do not run once one rejects."""
    for gate in gates:
        reason = gate(state, output)
        if reason:
            return reason
    return None
