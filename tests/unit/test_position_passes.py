"""The position of a For that has passes waiting: its JSON form, and what a reader accepts."""

import json
from typing import Any

import pytest

from aipr.language.parser import parse_procedure
from aipr.model import JsonObject, JsonValue
from aipr.runs.position import (
    FinishedPass,
    OpenLoop,
    Position,
    WaitingPass,
    position_json,
    read_position,
)
from aipr.runs.run_entries import add_entry

SOURCE = """Procedure shapes "A For with a loop inside."

Start "Input." {
  items: list "The items."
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

  Next_Step end
}

End "End." {
  Read notes
}
"""
PROCEDURE = parse_procedure(SOURCE)
ITEMS = ("a", "b", "c")
STATE: JsonObject = {"items": list(ITEMS)}


def _for(number: int, others: tuple[FinishedPass | WaitingPass, ...]) -> OpenLoop:
    return OpenLoop("each", number, items=ITEMS, state=STATE, exited={}, others=others)


WAITING = WaitingPass(
    2, {"items": list(ITEMS), "x": 1}, Position("work", {}, (OpenLoop("inner", 2),))
)
IN_FOR_WITH_WAITING = Position(
    "work",
    {},
    (_for(1, (WAITING, FinishedPass(3, "n3"))), OpenLoop("inner", 1)),
)


def _damaged(path: tuple[str | int, ...], value: object) -> Any:
    raw: Any = position_json(IN_FOR_WITH_WAITING)
    held = raw
    for key in path[:-1]:
        held = held[key]
    if value is None:
        del held[path[-1]]
    else:
        held[path[-1]] = value
    return raw


def test_a_for_with_a_pass_waiting_goes_through_json_and_back() -> None:
    through_json = json.loads(json.dumps(position_json(IN_FOR_WITH_WAITING)))
    assert read_position(through_json, PROCEDURE) == IN_FOR_WITH_WAITING
    assert position_json(IN_FOR_WITH_WAITING) == through_json


def test_a_for_with_a_pass_waiting_writes_its_passes_and_not_what_it_collected() -> None:
    written = position_json(IN_FOR_WITH_WAITING)["loops"]
    assert isinstance(written, list)
    first = written[0]
    assert isinstance(first, dict)
    assert "collected" not in first
    assert first["passes"] == [
        {
            "pass": 2,
            "state": {"items": ["a", "b", "c"], "x": 1},
            "step": "work",
            "exited": [],
            "loops": [{"loop": "inner", "pass": 2}],
        },
        {"pass": 3, "value": "n3"},
    ]


def test_a_for_without_passes_open_is_written_with_what_it_collected() -> None:
    position = Position("work", {}, (OpenLoop("each", 2, ITEMS, STATE, {}, ("n1",)),))
    written = position_json(position)["loops"]
    assert isinstance(written, list)
    first = written[0]
    assert isinstance(first, dict)
    assert first["collected"] == ["n1"]
    assert "passes" not in first


BROKEN: dict[str, tuple[tuple[str | int, ...], object]] = {
    "a pass repeated": (("loops", 0, "passes", 1, "pass"), 2),
    "the pass the run is in repeated": (("loops", 0, "passes", 1, "pass"), 1),
    "a gap between the passes": (("loops", 0, "passes", 1, "pass"), 4),
    "a pass outside the list": (("loops", 0, "passes", 1, "pass"), 5),
    "a pass of another type": (("loops", 0, "passes", 0, "pass"), "2"),
    "no passes": (("loops", 0, "passes"), []),
    "passes of another type": (("loops", 0, "passes"), "n3"),
    "a pass that is not an object": (("loops", 0, "passes", 1), "n3"),
    "a finished pass without its value": (("loops", 0, "passes", 1, "value"), None),
    "a waiting pass of a step of another loop": (("loops", 0, "passes", 0, "step"), "folding"),
    "a waiting pass of a step the procedure does not have": (
        ("loops", 0, "passes", 0, "step"),
        "nowhere",
    ),
    "a waiting pass without its state": (("loops", 0, "passes", 0, "state"), None),
    "a waiting pass with a state of another type": (("loops", 0, "passes", 0, "state"), []),
    "a waiting pass with exits of another type": (("loops", 0, "passes", 0, "exited"), {}),
    "a waiting pass without its loops": (("loops", 0, "passes", 0, "loops"), []),
    "a waiting pass in a loop that is not around its step": (
        ("loops", 0, "passes", 0, "loops", 0, "loop"),
        "fold",
    ),
}


@pytest.mark.parametrize(("path", "value"), BROKEN.values(), ids=BROKEN)
def test_a_for_with_passes_that_are_not_of_the_procedure_is_not_read(
    path: tuple[str | int, ...], value: object
) -> None:
    assert read_position(_damaged(path, value), PROCEDURE) is None


def _entry(step: str, *passes: tuple[str, int]) -> JsonObject:
    marks: list[JsonValue] = [{"loop": loop, "pass": number} for loop, number in passes]
    return {"step": step, "passes": marks} if passes else {"step": step}


def _steps(trace: list[JsonValue]) -> list[JsonValue]:
    return [entry["step"] for entry in trace if isinstance(entry, dict)]


def test_an_entry_goes_before_those_of_the_later_passes_of_its_for() -> None:
    trace: list[JsonValue] = [
        _entry("start"),
        _entry("look", ("each", 1)),
        _entry("look", ("each", 2)),
        _entry("look", ("each", 3)),
    ]
    add_entry(trace, _entry("approve", ("each", 1)))
    assert _steps(trace) == ["start", "look", "approve", "look", "look"]


def test_an_entry_of_the_last_pass_goes_at_the_end() -> None:
    trace: list[JsonValue] = [_entry("start"), _entry("look", ("each", 1))]
    add_entry(trace, _entry("write", ("each", 1)))
    add_entry(trace, _entry("end"))
    assert _steps(trace) == ["start", "look", "write", "end"]


def test_an_entry_of_an_inner_loop_goes_after_the_earlier_passes_of_the_inner_loop() -> None:
    trace: list[JsonValue] = [
        _entry("work", ("each", 1), ("inner", 1)),
        _entry("work", ("each", 1), ("inner", 2)),
        _entry("work", ("each", 2), ("inner", 1)),
    ]
    add_entry(trace, _entry("check", ("each", 1), ("inner", 2)))
    assert [_passes(entry) for entry in trace] == [
        [("each", 1), ("inner", 1)],
        [("each", 1), ("inner", 2)],
        [("each", 1), ("inner", 2)],
        [("each", 2), ("inner", 1)],
    ]


def test_an_entry_does_not_go_before_the_entries_of_another_loop() -> None:
    trace: list[JsonValue] = [_entry("work", ("other", 3))]
    add_entry(trace, _entry("look", ("each", 1)))
    assert _steps(trace) == ["work", "look"]


def _passes(entry: JsonValue) -> list[tuple[str, int]]:
    assert isinstance(entry, dict)
    listed = entry["passes"]
    assert isinstance(listed, list)
    found: list[tuple[str, int]] = []
    for each in listed:
        assert isinstance(each, dict)
        loop, number = each["loop"], each["pass"]
        assert isinstance(loop, str)
        assert isinstance(number, int)
        found.append((loop, number))
    return found
