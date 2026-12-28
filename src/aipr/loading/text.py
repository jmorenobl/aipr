"""Reading bytes as UTF-8 text; pure, no I/O."""

from aipr.language.lexer import plain_newlines


def decode_text(data: bytes) -> str:
    """UTF-8 text with universal newlines, as `Path.read_text` gives it.

    Raises UnicodeDecodeError on bytes that are not UTF-8; `not_text_reason` says why.
    """
    return plain_newlines(data.decode("utf-8"))


def not_text_reason(data: bytes, error: UnicodeDecodeError) -> str:
    """Why `data` is not text: the first byte that is not UTF-8."""
    return f"expected UTF-8 text, got the byte 0x{data[error.start]:02x}"
