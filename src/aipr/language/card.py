"""The shape of a block: its parts in order, and what it takes only once."""

from collections.abc import Sequence

from aipr.language.lexer import syntax_error


def series(items: Sequence[str], conjunction: str) -> str:
    """Items as a diagnostic lists them: `A, B and C`."""
    *others, last = items
    return f"{', '.join(others)} {conjunction} {last}" if others else last


class Once:
    """What a block has already written of the things it takes only once, by group."""

    def __init__(self, where: str) -> None:
        self.where = where
        self.written: dict[str, str] = {}

    def take(self, name: str, group: str, line: int) -> None:
        """Record `name`; an empty group repeats freely."""
        if not group:
            return
        first = self.written.get(group)
        if first == name:
            raise syntax_error(
                line, f"'{name}' is written twice in {self.where}, which takes it once"
            )
        if first is not None:
            raise syntax_error(
                line,
                f"'{name}' is written after '{first}' in {self.where}, which takes one of the two",
            )
        self.written[group] = name


class Card:
    """The part a step has reached, and the clause that opened it."""

    def __init__(self, order: str, once: Once) -> None:
        self.order = order
        self.once = once
        self.part = 0
        self.opener = ""

    def take(self, part: int, name: str, group: str, line: int) -> None:
        if part < self.part:
            raise syntax_error(line, f"'{name}' is written after '{self.opener}': {self.order}")
        if part > self.part:
            self.part, self.opener = part, name
        self.once.take(name, group, line)
