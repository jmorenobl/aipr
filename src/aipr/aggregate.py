"""Aggregate steps: each answer of a source is tested alone, then All, Any or None folds them."""

from aipr.model import Aggregation, JsonObject, JsonValue

_PLACES = 6


def _answer_value(answer: JsonValue) -> JsonValue:
    return answer["value"] if isinstance(answer, dict) and "value" in answer else answer


def _expected(aggregation: Aggregation) -> JsonValue:
    """What the condition compares with: true when there is no comparison."""
    if not aggregation.operator:
        return True
    if aggregation.value in ("true", "false"):
        return aggregation.value == "true"
    return aggregation.value


def _number(value: JsonValue) -> float | None:
    if isinstance(value, bool) or not isinstance(value, int | float):
        return None
    return float(value)


def _probability_of(answer: JsonValue, expected: JsonValue) -> float | None:
    """The probability the answer's value equals `expected`, if the answer carries one."""
    if not isinstance(answer, dict):
        return None
    if isinstance(expected, bool):
        noul = _number(answer.get("noul"))
        if noul is None:
            return None
        return noul if expected else 1 - noul
    probabilities = answer.get("probabilities")
    if not isinstance(probabilities, dict):
        return None
    return _number(probabilities.get(str(expected)))


def _probability(aggregation: Aggregation, answer: JsonValue) -> float | None:
    found = _probability_of(answer, _expected(aggregation))
    if found is None:
        return None
    return round(1 - found if aggregation.operator == "!=" else found, _PLACES)


def _resolve_answer(aggregation: Aggregation, source: str, answer: JsonValue) -> JsonObject:
    value = _answer_value(answer)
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


def resolve_answer(aggregation: Aggregation, source: str, answer: JsonValue) -> JsonObject:
    """How one answer fares against an aggregation's (or an Until's) condition."""
    return _resolve_answer(aggregation, source, answer)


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


def _list_answers(key: str, field: str, items: list[JsonValue]) -> list[tuple[str, JsonValue]]:
    """One answer per element, or per element's `field` when the source names one."""
    if not field:
        return [(f"{key}[{index}]", item) for index, item in enumerate(items)]
    return [
        (f"{key}[{index}].{field}", item.get(field) if isinstance(item, dict) else None)
        for index, item in enumerate(items)
    ]


def _answers(source: str, state: JsonObject) -> list[tuple[str, JsonValue]]:
    """The answers a source names, each with the name it is recorded under."""
    key, _, aggregation = source.partition(".")
    if key not in state:
        return []
    found = state[key]
    if isinstance(found, list):
        return _list_answers(key, aggregation, found)
    if not isinstance(found, dict):
        return [(source, found)]
    if aggregation:
        return [(source, found.get(aggregation))]
    if _is_flag_object(found) or _is_decision(found):
        return [(f"{key}.{name}", answer) for name, answer in found.items()]
    return [(source, found)]


def resolve(aggregation: Aggregation, state: JsonObject) -> list[JsonObject]:
    """How each answer of the aggregation's source resolved."""
    return [
        _resolve_answer(aggregation, source, answer)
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
