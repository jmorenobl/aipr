"""Unit tests of the loop keys: what a body step may read and what the keys hold."""

from collections.abc import Sequence

import pytest

from aipr.errors import ProcedureError
from aipr.loop_keys import body_keys, loop_view
from aipr.model import JsonObject, Loop, LoopPass, Procedure, Step
from aipr.validator import validate_route_plain_reads

INNER_STEP = Step("improve", "agent", loop="inner")
OUTER_STEP = Step("note", "agent", loop="outer")
AFTER = Step("publish", "agent")
NESTED = Procedure(
    "p",
    (INNER_STEP, OUTER_STEP, AFTER),
    (
        Loop("outer", "", 2, False, ("improve", "note"), "publish", 9, 1, "times"),
        Loop("inner", "", 2, False, ("improve",), "note", 5, 2, "times"),
    ),
)


@pytest.mark.parametrize(
    ("step", "keys"),
    [
        (INNER_STEP, {"index", "outer", "outer.index", "inner", "inner.index"}),
        (OUTER_STEP, {"index", "outer", "outer.index"}),
        (AFTER, set[str]()),
    ],
    ids=["nested body", "outer body", "outside"],
)
def test_body_keys_are_those_of_every_loop_around(step: Step, keys: set[str]) -> None:
    assert body_keys(NESTED, step) == keys


@pytest.mark.parametrize(
    ("passes", "exited", "view"),
    [
        ((), {}, {}),
        ((LoopPass("a", 1, 2),), {}, {"index": 0, "a": {"index": 0}}),
        (
            (LoopPass("a", 2, 2), LoopPass("b", 1, 2)),
            {},
            {"index": 0, "a": {"index": 1}, "b": {"index": 0}},
        ),
        ((), {"a": 0}, {"iterations": 0, "a": {"iterations": 0}}),
        (
            (),
            {"b": 3, "a": 1},
            {"iterations": 1, "a": {"iterations": 1}, "b": {"iterations": 3}},
        ),
    ],
    ids=["no loop", "one running", "nested", "no pass ran", "exit order"],
)
def test_loop_view(passes: Sequence[LoopPass], exited: dict[str, int], view: JsonObject) -> None:
    assert loop_view(passes, exited) == view


@pytest.mark.parametrize("key", ["index", "outer", "outer.index"])
def test_route_on_a_loop_key_is_condition_on_plain_value(key: str) -> None:
    route = Step("choose", "route", reads=(key,), reads_line=4, loop="outer")
    loop = Loop("outer", "", 2, False, ("choose",), "end", 9, 1, "times")
    with pytest.raises(ProcedureError, match=f"error condition_on_plain_value: {key} "):
        validate_route_plain_reads(Procedure("p", (route,), (loop,)))
