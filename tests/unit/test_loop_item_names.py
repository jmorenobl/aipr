"""The name of a loop's item: free at the loop and never written by its body."""

import pytest

from aipr.errors import ProcedureError
from aipr.language.parser import parse_procedure
from aipr.validation.producers import validate_duplicate_producers


def _agent(name: str, produces: str, ending: str = "Continue") -> str:
    """A Task_Agent in four lines, or five: its Produce is the second one."""
    return (
        f'Task_Agent {name} "Do it." {{\nProduce {produces}: string "A value."\n'
        f'Produce {name}_note: string "A note."\n{ending}\n}}\n'
    )


def _loop(header: str, body: str, exit_line: str = "Next_Step end") -> str:
    return f"{header} {{\n{body}{exit_line}\n}}\n"


def _each(body: str, item: str = "x", name: str = "each", exit_line: str = "Next_Step end") -> str:
    return _loop(f"For {name} Over lists As {item}, At_Most 2", body, exit_line)


def _collecting(name: str, into: str, exit_line: str) -> str:
    header = f"For {name} Over lists As row, At_Most 2, Collect out Into {into}"
    return _loop(header, _agent(f"{name}_step", "out"), exit_line)


def _validate(body: str, first: str = "each", inputs: str = 'lists: list "L."\n') -> None:
    start = f'Procedure p "P."\nStart "In." {{\n{inputs}Next_Step {first}\n}}\n'
    validate_duplicate_producers(parse_procedure(f'{start}{body}End "Done." {{\n}}\n'))


def _refused(body: str, problem: str, first: str = "each") -> None:
    with pytest.raises(ProcedureError, match=f"error duplicate_producer: {problem}"):
        _validate(body, first)


@pytest.mark.parametrize(
    ("body", "word"),
    [
        (_each(_agent("work", "x")), "For"),
        (_loop("Loop each Over lists As x, At_Most 2", _agent("work", "x")), "Loop"),
        (_each(_loop("Loop in 2 Times", _agent("work", "x"), "Continue")), "For"),
    ],
    ids=["a For", "a fold", "nested deeper"],
)
def test_body_step_producing_the_item_is_refused(body: str, word: str) -> None:
    _refused(body, f"x is produced in work and is the item of {word} each")


def test_nested_for_collecting_into_the_item_is_refused_on_its_header() -> None:
    body = _each(_collecting("in", "x", "Continue"), exit_line="Next_Step end")
    _refused(body, "x is the Into list of For in and is the item of For each")


@pytest.mark.parametrize(
    ("body", "first"),
    [
        (_agent("work", "x", "Next_Step each") + _each(_agent("in", "y")), "work"),
        (
            _loop(
                "Loop all 2 Times",
                _each(_agent("in", "y"), exit_line="Next_Step work") + _agent("work", "x"),
            ),
            "all",
        ),
        (
            _each(
                _agent("work", "x", "Next_Step inner")
                + _each(_agent("in", "y"), name="inner", item="x", exit_line="Continue"),
                item="o",
                name="around",
            ),
            "around",
        ),
    ],
    ids=["before the loop", "after it in a Loop around", "before it in the same For"],
)
def test_earlier_write_that_is_still_there_is_refused(body: str, first: str) -> None:
    _refused(body, "x is produced in work and is the item of For", first)


def test_start_input_named_like_the_item_is_refused() -> None:
    with pytest.raises(ProcedureError, match=r"x is produced in \S+ and is the item of For each"):
        _validate(_each(_agent("in", "y")), inputs='lists: list "L."\nx: string "X."\n')


@pytest.mark.parametrize(
    ("body", "first"),
    [
        (
            _each(_agent("in", "y"), exit_line="Next_Step work")
            + _agent("work", "x", "Next_Step end"),
            "each",
        ),
        (
            "Route pick {\nRead lists\nyes -> work\nno -> each\n}\n"
            + _agent("work", "x", "Next_Step end")
            + _each(_agent("in", "y")),
            "pick",
        ),
        (
            _each(
                _each(_agent("in", "y"), name="inner", exit_line="Next_Step work")
                + _agent("work", "x"),
                item="o",
                name="around",
            ),
            "around",
        ),
        (
            _each(_agent("work", "x"), item="o", name="first", exit_line="Next_Step each")
            + _each(_agent("in", "y")),
            "first",
        ),
        (
            _each(
                _each(_agent("work", "x"), item="o", name="first", exit_line="Continue")
                + _agent("tail", "t"),
                item="p",
                name="around",
                exit_line="Next_Step each",
            )
            + _each(_agent("in", "y")),
            "around",
        ),
    ],
    ids=[
        "written after the loop",
        "written on another branch",
        "written after it in a For around",
        "written by a pass of an earlier For",
        "written by a pass of a nested For",
    ],
)
def test_item_named_like_a_key_that_is_not_there_is_accepted(body: str, first: str) -> None:
    _validate(body, first)


def _rounds(outer: str, later: str) -> str:
    """A loop `outer` inside a Loop, its pass the loop with item x and then `later`."""
    header = f"{outer} every Over lists As o, At_Most 2"
    each = _each(_agent("in", "y"), exit_line="Next_Step work")
    return _loop("Loop rounds 2 Times", _loop(header, each + later, "Continue"))


_PRODUCES_X = _agent("work", "x")
_COLLECTS_X = _loop(
    "For work Over lists As row, At_Most 2, Collect out Into x",
    _agent("weigh", "out"),
    "Continue",
)


@pytest.mark.parametrize("later", [_PRODUCES_X, _COLLECTS_X], ids=["produced", "collected"])
def test_item_named_like_what_a_later_pass_of_a_loop_around_the_for_lacks_is_accepted(
    later: str,
) -> None:
    _validate(_rounds("For", later), "rounds")


@pytest.mark.parametrize(
    ("later", "problem"),
    [(_PRODUCES_X, "x is produced in work"), (_COLLECTS_X, "x is the Into list of For work")],
    ids=["produced", "collected"],
)
def test_item_named_like_what_the_next_pass_of_a_fold_holds_is_refused(
    later: str, problem: str
) -> None:
    _refused(_rounds("Loop", later), f"{problem} and is the item of For each", "rounds")


def test_item_named_like_a_key_a_loop_inside_the_for_pass_carries_round_is_refused() -> None:
    each = _each(_agent("in", "y"), exit_line="Next_Step work")
    rounds = _loop("Loop rounds 2 Times", each + _PRODUCES_X, "Continue")
    around = _each(rounds, item="o", name="around")
    _refused(around, "x is produced in work and is the item of For each", "around")


def test_item_named_like_an_earlier_into_list_is_refused() -> None:
    body = _collecting("first", "x", "Next_Step each") + _each(_agent("in", "y"))
    _refused(body, "x is the Into list of For first and is the item of For each", "first")


def test_into_list_left_by_a_pass_of_another_for_is_accepted() -> None:
    around = _each(
        _collecting("first", "x", "Continue"), item="o", name="around", exit_line="Next_Step each"
    )
    _validate(around + _each(_agent("in", "y")), "around")


def test_into_list_written_only_after_the_loop_is_accepted() -> None:
    body = _each(_agent("in", "y"), exit_line="Next_Step later")
    _validate(body + _collecting("later", "x", "Next_Step end"))


def test_item_named_like_the_item_of_a_loop_around_is_refused() -> None:
    inner = _each(_agent("in", "y"), name="inner", exit_line="Continue")
    _refused(
        _each(inner, name="around"),
        "x is the item of For around and is the item of For inner",
        "around",
    )
