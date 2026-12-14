"""The skill arm of the bench: the prompt that hands a procedure to an agent, and its answer."""

import json
from collections.abc import Sequence
from dataclasses import dataclass

from aipr.gates import type_gate, value_only_gate
from aipr.jsonio import parse_agent_answer
from aipr.model import Field, JsonObject, JsonValue, Procedure
from aipr.validator import required_end_keys

_OBJECT_KINDS = ("decide", "aggregate")
_CONTAINERS: dict[str, type] = {"object": dict, "list": list}


@dataclass(frozen=True)
class SkillAnswer:
    """The result of a skill answer, or why it does not complete the procedure."""

    result: JsonObject | None
    reason: str = ""


def _declared_fields(procedure: Procedure) -> dict[str, Field]:
    """Each key with the type its producer declares; Decide and Aggregate keys are objects."""
    fields: dict[str, Field] = {}
    for step in procedure.steps:
        for produced in step.produces:
            kind = "object" if step.kind in _OBJECT_KINDS else produced.type
            fields[produced.name] = Field(produced.name, kind, labels=produced.labels)
    for loop in procedure.loops:
        if loop.into:
            fields[loop.into] = Field(loop.into, "list")
    return fields


def _end_reads(procedure: Procedure) -> tuple[str, ...]:
    end = next((step for step in procedure.steps if step.kind == "end"), None)
    return end.reads if end else ()


def _key_line(field: Field) -> str:
    labels = f" one of {list(field.labels)}" if field.labels else ""
    return f"- {field.name}: {field.type}{labels}"


def build_skill_prompt(
    procedure: Procedure, source: str, files: Sequence[str], inputs: JsonObject
) -> str:
    """The single prompt the skill arm sends: the procedure itself and how to answer."""
    declared = _declared_fields(procedure)
    keys = [declared.get(key, Field(key, "object")) for key in _end_reads(procedure)]
    return "\n".join(
        [
            f"Skill: {procedure.name}",
            "Follow this procedure yourself, from Start to End. You are in a copy of its "
            "folder: read its files and run its scripts as the procedure says.",
            "procedure.aip:",
            source,
            f"Files: {', '.join(files)}",
            'A script reads one JSON object on stdin, {"state": {the keys its step reads}, '
            '"assets": {name without extension: content}, "expects": {key: type}}, '
            "and prints one JSON object.",
            f"Inputs: {json.dumps(inputs, sort_keys=True)}",
            "When you finish, print one JSON object with these keys "
            "(leave out any your path did not produce):",
            *(_key_line(field) for field in keys),
        ]
    )


def _rejection(field: Field, value: JsonValue) -> str | None:
    container = _CONTAINERS.get(field.type)
    if container is not None:
        return None if isinstance(value, container) else _not_of_type(field, value)
    answer: JsonObject = {field.name: value}
    return type_gate([field])({}, answer) or value_only_gate([field])({}, answer)


def _not_of_type(field: Field, value: JsonValue) -> str:
    return f"{field.name}: {value!r} is not of type {field.type}"


def read_skill_answer(procedure: Procedure, raw: str) -> SkillAnswer:
    """Check the answer against what End reads; the result holds only End's keys."""
    answer = parse_agent_answer(raw)
    if answer is None:
        return SkillAnswer(None, "the answer is not a JSON object")
    missing = next((key for key in required_end_keys(procedure) if key not in answer), None)
    if missing is not None:
        return SkillAnswer(None, f"missing key {missing}")
    declared = _declared_fields(procedure)
    result: JsonObject = {key: answer[key] for key in _end_reads(procedure) if key in answer}
    for key, value in result.items():
        reason = _rejection(declared.get(key, Field(key, "any")), value)
        if reason:
            return SkillAnswer(None, reason)
    return SkillAnswer(result)
