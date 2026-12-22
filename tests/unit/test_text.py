import pytest

from aipr.loading.text import decode_text, not_text_reason


def test_decode_text_turns_crlf_and_cr_into_plain_newlines() -> None:
    assert decode_text(b"line1\r\nline2\rline3\n") == "line1\nline2\nline3\n"


def test_not_text_reason_names_the_first_byte_that_is_not_utf8() -> None:
    data = "café".encode("latin-1")
    with pytest.raises(UnicodeDecodeError) as raised:
        decode_text(data)

    assert not_text_reason(data, raised.value) == "expected UTF-8 text, got the byte 0xe9"
