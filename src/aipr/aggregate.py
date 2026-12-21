"""Aggregate steps: each answer of a source is tested alone, then All, Any or None folds them."""

from aipr.jsonio import answer_value, as_number
from aipr.model import Aggregation, JsonObject, JsonValue

_PLACES = 6


def _expected(aggregation: Aggregation) -> JsonValue:
    """What the condition compares with: true when there is no comparison."""
    if not aggregation.operator:
        return True
    if aggregation.value in ("true", "false"):
        return aggregation.value == "true"
    return aggregation.value


def _probability_of(answer: JsonValue, expected: JsonValue) -> float | None:
    """The probability the answer's value equals `expected`, if the answer carries one."""
    if not isinstance(answer, dict):
        return None
    if isinstance(expected, bool):
        noul = as_number(answer.get("noul"))
        if noul is None:
            return None
        return noul if expected else 1 - noul
    probabilities = answer.get("probabilities")
    if not isinstance(probabilities, dict):
        return None
    return as_number(probabilities.get(str(expected)))


def _probability(aggregation: Aggregation, answer: JsonValue) -> float | None:
    found = _probability_of(answer, _expected(aggregation))
    if found is None:
        return None
    return round(1 - found if aggregation.operator == "!=" else found, _PLACES)


def resolve_answer(aggregation: Aggregation, source: str, answer: JsonValue) -> JsonObject:
    value = answer_value(answer)
    met = (value == _expected(aggregation)) != (aggregation.operator == "!=")
    probability = _probability(aggregation, answer)
    bar = aggregation.bar
    barred = bar is not None and (probability is None or probability <= bar)
    holds = aggregation.mode == "none" if barred else met
    return {
        "source": source,
        "value": value,
        "holds": holds,
        "probability": probability,
        "barred": barred,
    }


def _is_flag_object(found: JsonValue) -> bool:
    """Whether the value is a non-empty object of plain booleans, as an Aggregate writes."""
    return (
        isinstance(found, dict)
        and bool(found)
        and "value" not in found
        and all(isinstance(v, bool) for v in found.values())
    )


def _is_decision(found: JsonValue) -> bool:
    """Whether the value is a non-empty object of answer objects, as a Decide writes."""
    return (
        isinstance(found, dict)
        and bool(found)
        and all(isinstance(v, dict) and "value" in v for v in found.values())
    )


def _whole_answers(name: str, found: JsonValue) -> list[tuple[str, JsonValue]]:
    """One answer per member of a whole decision or Aggregate key, else the value as one answer."""
    if isinstance(found, dict) and (_is_flag_object(found) or _is_decision(found)):
        return [(f"{name}.{member}", answer) for member, answer in found.items()]
    return [(name, found)]


def _list_answers(key: str, field: str, items: list[JsonValue]) -> list[tuple[str, JsonValue]]:
    """One answer per innermost element, or per element's `field` when the source names one.

    A list inside the list is walked in turn, each element named by all its positions.
    Without a field, an element that is a whole decision gives one answer per question.
    """
    answers: list[tuple[str, JsonValue]] = []
    for index, item in enumerate(items):
        name = f"{key}[{index}]"
        if isinstance(item, list):
            answers.extend(_list_answers(name, field, item))
        elif field:
            answers.append((f"{name}.{field}", item.get(field) if isinstance(item, dict) else None))
        else:
            answers.extend(_whole_answers(name, item))
    return answers


def _answers(source: str, state: JsonObject) -> list[tuple[str, JsonValue]]:
    """The answers a source names, each with the name it is recorded under."""
    key, _, aggregation = source.partition(".")
    if key not in state:
        return []
    found = state[key]
    if isinstance(found, list):
        return _list_answers(key, aggregation, found)
    if isinstance(found, dict) and aggregation:
        return [(source, found.get(aggregation))]
    return _whole_answers(source, found)


def resolve(aggregation: Aggregation, state: JsonObject) -> list[JsonObject]:
    """How each answer of the aggregation's source resolved."""
    return [
        resolve_answer(aggregation, source, answer)
        for source, answer in _answers(aggregation.source, state)
    ]


def fold(mode: str, resolutions: list[JsonObject]) -> bool:
    """All, Any or None over the `holds` of the resolutions."""
    held = [resolution["holds"] is True for resolution in resolutions]
    if mode == "all":
        return all(held)
    if mode == "any":
        return any(held)
    return not any(held)
