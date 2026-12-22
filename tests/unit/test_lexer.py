"""Unit tests of the lexer: text in, tokens out, no I/O."""

import pytest

from aipr.errors import ProcedureError
from aipr.language.lexer import TokenKind, tokenize


def _values(text: str) -> list[str]:
    return [token.value for token in tokenize(text)]


def _shape(text: str) -> list[tuple[str, str]]:
    return [(token.kind.value, token.text) for token in tokenize(text)]


@pytest.mark.parametrize(
    ("written", "value"),
    [
        (r'"say \"hi\""', 'say "hi"'),
        (r'"a\\b"', "a\\b"),
        (r'"a\nb"', "a\nb"),
        (r'"a\tb"', "a\tb"),
        (r'"a\\nb"', "a\\nb"),
        (r'"\q \d C:\dir"', r"\q \d C:\dir"),
        ('"""say "hi" \\n"""', 'say "hi" \\n'),
        ('""', ""),
        ('""""""', ""),
        ('"a # b"', "a # b"),
    ],
)
def test_string_value_is_decoded_from_left_to_right(written: str, value: str) -> None:
    assert _values(written) == [value]


def test_string_keeps_its_text_as_written() -> None:
    assert tokenize(r'"a\nb"')[0].text == r'"a\nb"'


def test_multiline_string_keeps_its_newlines_and_indentation() -> None:
    assert _values('"""one\n  two\n"""') == ["one\n  two\n"]


def test_token_after_a_multiline_string_has_its_own_line() -> None:
    tokens = tokenize('"a\nb" next')
    assert [(token.kind, token.line) for token in tokens] == [
        (TokenKind.STRING, 1),
        (TokenKind.WORD, 2),
    ]


@pytest.mark.parametrize(
    ("text", "shape"),
    [
        ("calm->end", [("word", "calm"), ("sign", "->"), ("word", "end")]),
        ("a == b", [("word", "a"), ("sign", "=="), ("word", "b")]),
        ("a != b", [("word", "a"), ("sign", "!="), ("word", "b")]),
        ("a = b", [("word", "a"), ("sign", "="), ("word", "b")]),
        ("a=b", [("word", "a"), ("sign", "="), ("word", "b")]),
        ("{}[],:", [("sign", sign) for sign in "{}[],:"]),
        ("scripts/a-b.py", [("word", "scripts/a-b.py")]),
        ("3.10 /usr/bin/env w/", [("word", "3.10"), ("word", "/usr/bin/env"), ("word", "w/")]),
        ("tone.value", [("word", "tone.value")]),
    ],
)
def test_words_and_signs_split_where_the_grammar_says(
    text: str, shape: list[tuple[str, str]]
) -> None:
    assert _shape(text) == shape


def test_comment_at_the_end_of_the_file_needs_no_newline() -> None:
    assert _values("a # note") == ["a"]


def test_comment_ends_with_its_line() -> None:
    assert [token.line for token in tokenize("a # note\nb")] == [1, 2]


@pytest.mark.parametrize(
    ("text", "line"),
    [('x\n"never closed', 2), ('x\n"""never\nclosed', 2)],
)
def test_string_never_closed_is_a_syntax_error_at_its_opening_quote(text: str, line: int) -> None:
    message = f"procedure.aip:{line}: error syntax_error: unterminated string: this quote is never"
    with pytest.raises(ProcedureError, match=message):
        tokenize(text)


def test_unexpected_character_is_a_syntax_error_at_its_line() -> None:
    with pytest.raises(ProcedureError, match=r"procedure\.aip:2: .* unexpected character ';'"):
        tokenize("a\nb;")


def test_a_lone_bang_is_an_unexpected_character() -> None:
    with pytest.raises(ProcedureError, match="unexpected character '!'"):
        tokenize("a ! b")
