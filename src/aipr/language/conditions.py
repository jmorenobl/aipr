"""The condition an Until and an aggregation share: `== value` and `With Probability_Above n`."""

import re
from dataclasses import dataclass

from aipr.language.cursor import Cursor

NUMBER = re.compile(r"\d+(?:\.\d+)?")
BAR_INTRODUCERS = ("with", "w/")
BAR_NAMES = ("probability_above", "probability", "prob")


@dataclass(frozen=True)
class Condition:
    """What follows the key a condition watches, each part as written, empty when absent."""

    operator: str = ""
    value: str = ""
    bar: str = ""


def read_condition(cursor: Cursor, line: int) -> Condition:
    operator = value = bar = ""
    if cursor.at_sign("==") or cursor.at_sign("!="):
        operator = cursor.advance().text
        value = cursor.expect_word(f"a value after '{operator}'", line).text
    if cursor.accept_word(BAR_INTRODUCERS):
        cursor.expect_one_of(BAR_NAMES, "Probability_Above after 'With'", line)
        bar = cursor.expect_word("a number after 'Probability_Above'", line, NUMBER).text
    return Condition(operator, value, bar)
