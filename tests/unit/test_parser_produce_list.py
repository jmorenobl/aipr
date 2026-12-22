"""A Produce that names several keys, separated by commas."""

import pytest

from aipr.errors import ProcedureError
from aipr.language.parser import parse_procedure
from aipr.model import Field, Step


def _hello(produce: str) -> Step:
    text = "\n".join(
        [
            'Procedure greet "Greet."',
            'Task_Agent hello "Greet." {',
            produce,
            "Next_Step end",
            "}",
            'End "Done." {}',
        ]
    )
    return parse_procedure(text).step("hello")


@pytest.mark.parametrize(
    ("produce", "fields"),
    [
        (
            'Produce greeting: string "Hi.", mood: string',
            (Field("greeting", "string", "Hi.", line=3), Field("mood", "string", line=3)),
        ),
        (
            "Produce greeting: string,\nmood: choice [warm, cold]",
            (
                Field("greeting", "string", line=3),
                Field("mood", "choice", labels=("warm", "cold"), line=3),
            ),
        ),
        (
            "Produce greeting: string\nmood: string, words: integer",
            (
                Field("greeting", "string", line=3),
                Field("mood", "string", line=4),
                Field("words", "integer", line=4),
            ),
        ),
        (
            "Produce greeting: string, use: string",
            (Field("greeting", "string", line=3), Field("use", "string", line=3)),
        ),
    ],
    ids=["one_line", "wrapped_after_a_comma", "on_a_continuation_line", "lowercase_keyword"],
)
def test_a_produce_keeps_every_key(produce: str, fields: tuple[Field, ...]) -> None:
    assert _hello(produce).produces == fields


@pytest.mark.parametrize(
    ("produce", "message"),
    [
        (
            "Produce greeting: string,",
            "3: error syntax_error: expected a key after ',', got 'Next_Step'",
        ),
        (
            'Produce greeting: string, "Hi."',
            "3: error syntax_error: expected a key after ',', got a string",
        ),
        (
            "Produce greeting: string\nmood: string,",
            "4: error syntax_error: expected a key after ',', got 'Next_Step'",
        ),
        (
            "Produce greeting: string, mood",
            "3: error missing_type: mood is produced in hello without a type; write mood: <type>",
        ),
    ],
    ids=["no_key", "not_a_word", "no_key_on_a_continuation_line", "no_type"],
)
def test_a_comma_promises_a_key_with_its_type(produce: str, message: str) -> None:
    with pytest.raises(ProcedureError) as raised:
        _hello(produce)

    assert str(raised.value) == f"procedure.aip:{message}"
