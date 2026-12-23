"""The position of a run: its JSON form, and what a reader accepts as one of a procedure."""

import json
from collections.abc import Callable
from copy import deepcopy

import pytest

from aipr.language.parser import parse_procedure
from aipr.model import JsonObject, JsonValue
from aipr.runs.position import ExitedLoop, OpenLoop, Position, position_json, read_position

SOURCE = """Procedure shapes "Every shape of loop."

Start "Input." {
  items: list "The items."
  Next_Step top
}

Task_Agent top "Top." {
  Produce x: string "X."
  Next_Step each
}

For each Over items As item, At_Most 3, Collect note Into notes {
  Loop inner 2 Times {
    Task_Agent work "Work." {
      Produce note: string "Note."
      Continue
    }

    Continue
  }

  Next_Step fold
}

Loop fold Over items As other, At_Most 3 {
  Task_Agent folding "Fold." {
    Produce y: string "Y."
    Continue
  }

  Next_Step wait
}

Loop wait Until done, At_Most 3 {
  Task_Agent waiting "Wait." {
    Produce done: true_or_false "Done."
    Continue
  }

  Next_Step end
}

End "End." {
  Read notes
}
"""
PROCEDURE = parse_procedure(SOURCE)
ITEMS = ("a", "b", "c")
AT_TOP = Position("top")
IN_TIMES_IN_FOR = Position(
    "work",
    (ExitedLoop("wait", 1),),
    (
        OpenLoop(
            "each",
            2,
            items=ITEMS,
            state={"items": list(ITEMS), "x": "y"},
            exited=(ExitedLoop("fold", 3),),
            collected=("n1",),
        ),
        OpenLoop("inner", 2),
    ),
)
IN_OVER = Position("folding", (), (OpenLoop("fold", 3, items=ITEMS),))
IN_UNTIL = Position("waiting", (ExitedLoop("each", 3),), (OpenLoop("wait", 2),))
SHAPES = {
    "no loop": AT_TOP,
    "times inside a for": IN_TIMES_IN_FOR,
    "over": IN_OVER,
    "until": IN_UNTIL,
}


@pytest.mark.parametrize("position", SHAPES.values(), ids=SHAPES)
def test_a_position_goes_through_json_and_back(position: Position) -> None:
    through_json = json.loads(json.dumps(position_json(position)))
    assert read_position(through_json, PROCEDURE) == position


def test_the_json_of_a_for_has_what_the_pass_needs_to_go_on() -> None:
    loops = position_json(IN_TIMES_IN_FOR)["loops"]
    assert loops == [
        {
            "loop": "each",
            "pass": 2,
            "items": ["a", "b", "c"],
            "state": {"items": ["a", "b", "c"], "x": "y"},
            "exited": [{"loop": "fold", "iterations": 3}],
            "collected": ["n1"],
        },
        {"loop": "inner", "pass": 2},
    ]


def test_the_json_of_a_position_says_the_exits_in_order() -> None:
    exited = Position("top", (ExitedLoop("wait", 1), ExitedLoop("each", 3)))
    assert position_json(exited)["exited"] == [
        {"loop": "wait", "iterations": 1},
        {"loop": "each", "iterations": 3},
    ]


def test_what_is_read_is_a_copy() -> None:
    raw = position_json(IN_TIMES_IN_FOR)
    read = read_position(raw, PROCEDURE)
    assert read is not None
    _object(_loop(raw, 0)["state"])["x"] = "changed"
    assert read == IN_TIMES_IN_FOR


def _object(value: JsonValue) -> JsonObject:
    assert isinstance(value, dict)
    return value


def _loop(raw: JsonObject, index: int) -> JsonObject:
    loops = raw["loops"]
    assert isinstance(loops, list)
    return _object(loops[index])


def _held(container: JsonValue, key: str | int) -> JsonValue:
    if isinstance(container, list) and isinstance(key, int):
        return container[key]
    return _object(container)[str(key)]


def _put(container: JsonValue, key: str | int, value: JsonValue) -> None:
    if isinstance(container, list) and isinstance(key, int):
        container[key] = value
    else:
        _object(container)[str(key)] = value


def _set(path: tuple[str | int, ...], value: JsonValue) -> Callable[[JsonObject], None]:
    def change(raw: JsonObject) -> None:
        held: JsonValue = raw
        for key in path[:-1]:
            held = _held(held, key)
        _put(held, path[-1], value)

    return change


def _drop_from_loop(index: int, key: str) -> Callable[[JsonObject], None]:
    def drop(raw: JsonObject) -> None:
        del _loop(raw, index)[key]

    return drop


def _drop(key: str) -> Callable[[JsonObject], None]:
    def drop(raw: JsonObject) -> None:
        del raw[key]

    return drop


BROKEN = {
    "no step": _drop("step"),
    "no exited": _drop("exited"),
    "no loops": _drop("loops"),
    "step of another type": _set(("step",), 7),
    "step the procedure does not have": _set(("step",), "nowhere"),
    "step of another loop": _set(("step",), "folding"),
    "step that is a loop": _set(("step",), "each"),
    "loops of another type": _set(("loops",), "each"),
    "fewer loops than the step has": _set(("loops",), []),
    "loop that is not an object": _set(("loops", 1), "inner"),
    "loop that is not the one around the step": _set(("loops", 1, "loop"), "fold"),
    "pass of another type": _set(("loops", 1, "pass"), "2"),
    "pass that is a boolean": _set(("loops", 1, "pass"), True),
    "pass 0": _set(("loops", 1, "pass"), 0),
    "pass over the cap of a Times": _set(("loops", 1, "pass"), 3),
    "exits of another type": _set(("exited",), {}),
    "exit that is not an object": _set(("exited",), ["wait"]),
    "exit of a loop the procedure does not have": _set(
        ("exited",), [{"loop": "nowhere", "iterations": 1}]
    ),
    "exit with a count of another type": _set(("exited",), [{"loop": "wait", "iterations": "1"}]),
    "exit with a negative count": _set(("exited",), [{"loop": "wait", "iterations": -1}]),
    "no items in a for": _drop_from_loop(0, "items"),
    "pass outside the list": _set(("loops", 0, "pass"), 4),
    "items of another type": _set(("loops", 0, "items"), "abc"),
    "items over the cap": _set(("loops", 0, "items"), ["a", "b", "c", "d"]),
    "no state in a for": _drop_from_loop(0, "state"),
    "state of another type": _set(("loops", 0, "state"), []),
    "exits of a for of another type": _set(("loops", 0, "exited"), None),
    "collected of another length": _set(("loops", 0, "collected"), []),
    "collected of another type": _set(("loops", 0, "collected"), "n1"),
}


@pytest.mark.parametrize("change", BROKEN.values(), ids=BROKEN)
def test_a_position_that_is_not_one_of_the_procedure_is_not_read(
    change: Callable[[JsonObject], None],
) -> None:
    raw = deepcopy(position_json(IN_TIMES_IN_FOR))
    change(raw)
    assert read_position(raw, PROCEDURE) is None


@pytest.mark.parametrize("raw", [None, "top", 3, [], {}])
def test_what_is_not_an_object_with_a_step_is_not_read(raw: JsonValue) -> None:
    assert read_position(raw, PROCEDURE) is None


def test_an_over_that_is_not_given_its_list_is_not_read() -> None:
    raw = position_json(IN_OVER)
    _drop_from_loop(0, "items")(raw)
    assert read_position(raw, PROCEDURE) is None


def test_a_pass_of_an_until_over_its_cap_is_not_read() -> None:
    raw = position_json(Position("waiting", (), (OpenLoop("wait", 4),)))
    assert read_position(raw, PROCEDURE) is None
