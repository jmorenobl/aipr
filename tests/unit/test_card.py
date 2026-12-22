"""Unit tests of the shape of a block: the order of its parts and what it takes once."""

import pytest

from aipr.errors import ProcedureError
from aipr.language.card import Card, Once, series


@pytest.mark.parametrize(
    ("items", "listed"),
    [(["A"], "A"), (["A", "B"], "A and B"), (["A", "B", "C"], "A, B and C")],
)
def test_a_series_is_joined_by_commas_and_the_conjunction(items: list[str], listed: str) -> None:
    assert series(items, "and") == listed


@pytest.mark.parametrize(
    ("written", "message"),
    [
        (
            [("Run_Script", "script"), ("Run_Script", "script")],
            "'Run_Script' is written twice in hello, which takes it once",
        ),
        (
            [("Next_Step", "exit"), ("Continue", "exit")],
            "'Continue' is written after 'Next_Step' in hello, which takes one of the two",
        ),
        (
            [("Continue", "exit"), ("Next_Step", "exit")],
            "'Next_Step' is written after 'Continue' in hello, which takes one of the two",
        ),
    ],
)
def test_a_second_clause_of_a_group_is_refused(
    written: list[tuple[str, str]], message: str
) -> None:
    once = Once("hello")
    once.take(*written[0], 3)

    with pytest.raises(ProcedureError) as raised:
        once.take(*written[1], 4)

    assert str(raised.value) == f"procedure.aip:4: error syntax_error: {message}"


@pytest.mark.parametrize(
    "written",
    [
        [("Read", ""), ("Read", "")],
        [("Command", "command"), ("Run_Script", "script")],
    ],
)
def test_a_repeating_clause_and_another_group_are_taken(written: list[tuple[str, str]]) -> None:
    once = Once("hello")
    for name, group in written:
        once.take(name, group, 3)


@pytest.mark.parametrize(("first", "second"), [(1, 1), (1, 2), (2, 2), (2, 4), (3, 3)])
def test_a_part_at_or_after_the_one_reached_is_taken(first: int, second: int) -> None:
    card = Card("the order", Once("hello"))
    card.take(first, "A", "", 3)
    card.take(second, "B", "", 4)


@pytest.mark.parametrize(("first", "second"), [(2, 1), (3, 1), (3, 2), (4, 1), (4, 2), (4, 3)])
def test_a_part_before_the_one_reached_names_the_clause_that_opened_it(
    first: int, second: int
) -> None:
    card = Card("the order", Once("hello"))
    card.take(first, "Opener", "", 3)
    card.take(first, "Another", "", 4)

    with pytest.raises(ProcedureError) as raised:
        card.take(second, "Late", "", 5)

    assert str(raised.value) == (
        "procedure.aip:5: error syntax_error: 'Late' is written after 'Opener': the order"
    )


def test_the_order_is_judged_before_the_once() -> None:
    card = Card("the order", Once("hello"))
    card.take(2, "Run_Script", "script", 3)
    card.take(3, "Produce", "", 4)

    with pytest.raises(ProcedureError, match="'Run_Script' is written after 'Produce'"):
        card.take(2, "Run_Script", "script", 5)
