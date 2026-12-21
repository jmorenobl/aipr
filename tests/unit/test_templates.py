from dataclasses import replace

import pytest

from aipr.errors import ProcedureError
from aipr.model import Field, JsonObject, Procedure, Question, Step
from aipr.templates import fill_paths, interpolated_paths
from aipr.validation.reads import validate_reads, validate_reads_available


@pytest.mark.parametrize(
    ("text", "paths"),
    [
        ("Greet {name}.", ("name",)),
        ("{a_1} and {tone.value}", ("a_1", "tone.value")),
        ("{assets[style]}", ()),
        ('{ name } {} {"a": 1} {Name} {_x} {1} {name.}', ()),
    ],
)
def test_only_well_formed_holes_are_paths(text: str, paths: tuple[str, ...]) -> None:
    assert interpolated_paths(text) == paths


@pytest.mark.parametrize(
    ("text", "state", "filled"),
    [
        ("{a.b}", {"a": {"b": "deep"}}, "deep"),
        ("{n} {flag}", {"n": 3, "flag": True}, "3 true"),
        ("{assets[style]}", {"name": "Ana"}, "Use {name}."),
        ("{quoted}", {"quoted": "{name}", "name": "Ana"}, "{name}"),
        ("{gone} {assets[gone]} {Name}", {"Name": "Ana"}, "{gone} {assets[gone]} {Name}"),
    ],
)
def test_holes_are_filled_in_one_pass(text: str, state: JsonObject, filled: str) -> None:
    assert fill_paths(text, state, {"style": "Use {name}."}) == filled


def _agent(instruction: str, prompt_file: str = "") -> Procedure:
    start = Step("start", "start", produces=(Field("name", "string"),), next_step="hello")
    hello = Step(
        "hello",
        "agent",
        instruction=instruction,
        line=8,
        prompt_file=prompt_file,
        prompt_line=9 if prompt_file else 0,
    )
    return Procedure("p", (start, hello))


@pytest.mark.parametrize(("prompt_file", "line"), [("", 8), ("assets/hello.md", 9)])
def test_interpolating_a_key_nothing_produces_is_unknown_key(prompt_file: str, line: int) -> None:
    expected = (
        f"procedure.aip:{line}: error unknown_key: nme is read in hello before any step produces it"
    )
    with pytest.raises(ProcedureError, match=expected):
        validate_reads(_agent("Greet {nme}.", prompt_file))


@pytest.mark.parametrize(
    "read",
    [
        {"reads": ("farewell",)},
        {"instruction": "Remember {farewell}."},
        {"questions": (Question("q", "true_or_false", instruction="{farewell}?", line=8),)},
    ],
    ids=["Read", "prompt", "question"],
)
def test_reading_a_key_only_a_later_step_produces_is_unavailable_key(
    read: dict[str, object],
) -> None:
    procedure = _agent("Greet.")
    start, hello = procedure.steps
    reader = replace(hello, **{"next_step": "bye", "reads_line": 8, **read})
    if "questions" in read:
        reader = replace(reader, kind="decide")
    bye = Step("bye", "agent", produces=(Field("farewell", "string"),))
    looked = replace(procedure, steps=(start, reader, bye))

    validate_reads(looked)
    with pytest.raises(ProcedureError, match=r":8: error unavailable_key: farewell is read in"):
        validate_reads_available(looked)


def test_interpolating_a_field_of_a_plain_key_is_unknown_field() -> None:
    with pytest.raises(
        ProcedureError,
        match=r"procedure\.aip:8: error unknown_field: name is a string and has no field first",
    ):
        validate_reads(_agent("Greet {name.first}."))


def test_interpolating_a_key_the_step_does_not_read_is_accepted() -> None:
    procedure = _agent("Greet {name}, not { nme }.")
    validate_reads(procedure)
    validate_reads_available(procedure)
