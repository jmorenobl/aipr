"""The position of a run: its JSON form, and what a reader accepts as one of a procedure."""

import json
from typing import Any

import pytest

from aipr.language.parser import parse_procedure
from aipr.model import JsonValue
from aipr.runs.position import OpenLoop, Position, position_json, read_position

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
    {"wait": 1},
    (
        OpenLoop(
            "each",
            2,
            items=ITEMS,
            state={"items": list(ITEMS), "x": "y"},
            exited={"fold": 3},
            collected=("n1",),
        ),
        OpenLoop("inner", 2),
    ),
)
IN_OVER = Position("folding", {}, (OpenLoop("fold", 3, items=ITEMS),))
IN_UNTIL = Position("waiting", {"each": 3}, (OpenLoop("wait", 2),))
SHAPES = {
    "no loop": AT_TOP,
    "times inside a for": IN_TIMES_IN_FOR,
    "over": IN_OVER,
    "until": IN_UNTIL,
}


@pytest.mark.parametrize("position", SHAPES.values(), ids=SHAPES)
def test_a_position_goes_through_json_and_back(position: Position) -> None:
    through_json = json.loads(json.dumps(position_json(position)))
    read = read_position(through_json, PROCEDURE)
    assert read == position
    assert position_json(read) == through_json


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
    exited = Position("top", {"wait": 1, "each": 3})
    assert position_json(exited)["exited"] == [
        {"loop": "wait", "iterations": 1},
        {"loop": "each", "iterations": 3},
    ]


GONE = object()
"""In place of a value: the key is taken away."""


def _damaged(position: Position, path: tuple[str | int, ...], value: object) -> Any:
    """The JSON of a position with the value at `path` changed, or gone."""
    raw: Any = position_json(position)
    held = raw
    for key in path[:-1]:
        held = held[key]
    if value is GONE:
        del held[path[-1]]
    else:
        held[path[-1]] = value
    return raw


BROKEN = {
    "no step": (("step",), GONE),
    "no exited": (("exited",), GONE),
    "no loops": (("loops",), GONE),
    "step of another type": (("step",), 7),
    "step the procedure does not have": (("step",), "nowhere"),
    "step of another loop": (("step",), "folding"),
    "step that is a loop": (("step",), "each"),
    "loops of another type": (("loops",), "each"),
    "fewer loops than the step has": (("loops",), []),
    "loop that is not an object": (("loops", 1), "inner"),
    "loop that is not the one around the step": (("loops", 1, "loop"), "fold"),
    "pass of another type": (("loops", 1, "pass"), "2"),
    "pass that is a boolean": (("loops", 1, "pass"), True),
    "pass 0": (("loops", 1, "pass"), 0),
    "pass over the cap of a Times": (("loops", 1, "pass"), 3),
    "exits of another type": (("exited",), {}),
    "exit that is not an object": (("exited",), ["wait"]),
    "exit of a loop the procedure does not have": (
        ("exited",),
        [{"loop": "nowhere", "iterations": 1}],
    ),
    "exit with a count of another type": (("exited",), [{"loop": "wait", "iterations": "1"}]),
    "exit with a negative count": (("exited",), [{"loop": "wait", "iterations": -1}]),
    "no items in a for": (("loops", 0, "items"), GONE),
    "pass outside the list": (("loops", 0, "pass"), 4),
    "items of another type": (("loops", 0, "items"), "abc"),
    "items over the cap": (("loops", 0, "items"), ["a", "b", "c", "d"]),
    "no state in a for": (("loops", 0, "state"), GONE),
    "state of another type": (("loops", 0, "state"), []),
    "exits of a for of another type": (("loops", 0, "exited"), None),
    "collected of another length": (("loops", 0, "collected"), []),
    "collected of another type": (("loops", 0, "collected"), "n1"),
}


@pytest.mark.parametrize(("path", "value"), BROKEN.values(), ids=BROKEN)
def test_a_position_that_is_not_one_of_the_procedure_is_not_read(
    path: tuple[str | int, ...], value: object
) -> None:
    assert read_position(_damaged(IN_TIMES_IN_FOR, path, value), PROCEDURE) is None


@pytest.mark.parametrize("raw", [None, "top", 3, [], {}])
def test_what_is_not_an_object_with_a_step_is_not_read(raw: JsonValue) -> None:
    assert read_position(raw, PROCEDURE) is None


def test_an_over_that_is_not_given_its_list_is_not_read() -> None:
    assert read_position(_damaged(IN_OVER, ("loops", 0, "items"), GONE), PROCEDURE) is None


def test_a_pass_of_an_until_over_its_cap_is_not_read() -> None:
    raw = position_json(Position("waiting", {}, (OpenLoop("wait", 4),)))
    assert read_position(raw, PROCEDURE) is None
