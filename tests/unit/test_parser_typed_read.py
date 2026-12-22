"""A Read that gives its key a type, and maybe a description."""

import pytest

from aipr.errors import ProcedureError
from aipr.language.parser import parse_procedure
from aipr.model import Field, Step


def _hello(read: str, header: str = "") -> Step:
    text = "\n".join(
        [
            header,
            'Procedure greet "Greet."',
            'Task_Agent hello "Greet." {',
            read,
            "}",
            'End "Done." {}',
        ]
    )
    return parse_procedure(text).step("hello")


@pytest.mark.parametrize(
    ("read", "keys", "typed"),
    [
        ("Read name", ("name",), ()),
        ("Read name: string", ("name",), (Field("name", "string", line=4),)),
        (
            'Read name: string "Who."',
            ("name",),
            (Field("name", "string", "Who.", line=4),),
        ),
        (
            "Read tone, verdict.polite: boolean, topic",
            ("tone", "verdict.polite", "topic"),
            (Field("verdict.polite", "boolean", line=4),),
        ),
        ("Input tone: choice", ("tone",), (Field("tone", "choice", line=4),)),
    ],
    ids=["plain", "typed", "described", "mixed", "written_input"],
)
def test_a_read_keeps_its_keys_and_its_types(
    read: str, keys: tuple[str, ...], typed: tuple[Field, ...]
) -> None:
    step = _hello(read)

    assert (step.reads, step.typed_reads) == (keys, typed)


def test_the_description_of_a_typed_read_may_be_a_named_string() -> None:
    step = _hello("Read name: string who", header='who = "Who is greeted."')

    assert step.typed_reads[0].description == "Who is greeted."


@pytest.mark.parametrize(
    ("read", "message"),
    [
        ("Read name: text", "expected a type after 'name:', got 'text'"),
        ("Read tone: choice [a, b]", "a Read never lists labels: they go where tone is produced"),
        ("Read name: string, Produce", "expected a key after ',', got 'Produce'"),
    ],
    ids=["unknown_type", "labels", "comma_without_a_key"],
)
def test_a_malformed_typed_read_is_a_syntax_error(read: str, message: str) -> None:
    with pytest.raises(ProcedureError) as raised:
        _hello(read)

    assert str(raised.value) == f"procedure.aip:4: error syntax_error: {message}"
