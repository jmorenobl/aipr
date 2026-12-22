"""The words of a Command clause (pure, no I/O)."""

import shlex

from aipr.language.lexer import syntax_error


def split_command(text: str, step: str, line: int) -> tuple[str, ...]:
    """Split a command line as a shell would; no shell ever reads it."""
    try:
        words = shlex.split(text)
    except ValueError as error:
        raise syntax_error(
            line, f"the Command of {step} does not split into words; check its quotes"
        ) from error
    if not words:
        raise syntax_error(line, f"the Command of {step} is empty; write the command line")
    return tuple(words)
