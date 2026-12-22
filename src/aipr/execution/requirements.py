"""The Requires check: what the machine lacks of what a procedure declares."""

from collections.abc import Sequence
from itertools import zip_longest


def _numbers(version: str) -> tuple[int, ...]:
    return tuple(int(part) for part in version.split("."))


def _at_least(found: tuple[int, ...], wanted: tuple[int, ...]) -> bool:
    """Number-by-number comparison, the shorter version padded with zeros."""
    for have, need in zip_longest(found, wanted, fillvalue=0):
        if have != need:
            return have > need
    return True


def unmet(requires: Sequence[tuple[str, str]], found: tuple[int, ...]) -> list[str]:
    """The requirements the python version `found` does not meet, each as a phrase."""
    shown = ".".join(str(part) for part in found)
    return [
        f"interpreter {interpreter}>={version} (found {shown})"
        for interpreter, version in requires
        if not _at_least(found, _numbers(version))
    ]
