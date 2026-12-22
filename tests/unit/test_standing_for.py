import pytest

from aipr.model import Field, Loop, Procedure, Step
from aipr.validation.declarations import standing_for
from aipr.validation.loop_reads import over_problem


def _for(
    name: str, items: str, item: str, collect: str = "", into: str = "", parent: str = ""
) -> Loop:
    return Loop(
        name, "", 3, False, ("note",), "", 1, 1, "for", items, item, collect, into, parent=parent
    )


SPLIT = _for("split", "tickets", "ticket", "complaints", "groups")
AGAIN = _for("again", "groups", "group")
PARTS = _for("parts", "group", "complaint", parent="again")


def _procedure(*loops: Loop, collected: str = "string") -> Procedure:
    start = Step("s", "start", produces=(Field("tickets", "list"),))
    note = Step("note", "agent", produces=(Field("complaints", collected),))
    return Procedure("p", (start, note), loops)


@pytest.mark.parametrize(
    ("loops", "loop", "path", "expected"),
    [
        pytest.param((SPLIT, AGAIN), AGAIN, "group", "complaints", id="a collected item"),
        pytest.param((SPLIT, AGAIN), AGAIN, "group.ready", "complaints.ready", id="its field"),
        pytest.param(
            (SPLIT, AGAIN, PARTS), PARTS, "group", "complaints", id="the item of a loop around"
        ),
        pytest.param(
            (SPLIT, AGAIN, _for("also", "tickets", "t", "complaints", "groups")),
            AGAIN,
            "group",
            "complaints",
            id="two For that collect one key",
        ),
        pytest.param(
            (SPLIT, AGAIN, _for("also", "tickets", "t", "mood", "groups")),
            AGAIN,
            "group",
            None,
            id="two For that collect two keys",
        ),
        pytest.param((SPLIT,), SPLIT, "ticket", None, id="the item of a list nothing collected"),
        pytest.param((SPLIT, AGAIN), AGAIN, "tickets", "tickets", id="no item"),
        pytest.param((SPLIT, AGAIN), SPLIT, "group", "group", id="the item of a loop not around"),
        pytest.param((SPLIT, AGAIN), None, "group", "group", id="outside every loop"),
    ],
)
def test_an_item_stands_for_the_key_collected_into_its_list(
    loops: tuple[Loop, ...], loop: Loop | None, path: str, expected: str | None
) -> None:
    assert standing_for(_procedure(*loops), loop, path) == expected


NOT_A_LIST = "type_mismatch: group is the list of For parts but it is not a list"


@pytest.mark.parametrize(
    ("collected", "expected"),
    [
        pytest.param("string", NOT_A_LIST, id="a string"),
        pytest.param("decision", NOT_A_LIST, id="a decision"),
        pytest.param("list", "", id="a list"),
        pytest.param("array", "", id="the alias of list"),
    ],
)
def test_over_an_outer_item_needs_the_collected_key_to_be_a_list(
    collected: str, expected: str
) -> None:
    procedure = _procedure(SPLIT, AGAIN, PARTS, collected=collected)
    assert over_problem(procedure, PARTS, set()) == expected


def test_a_collected_key_nothing_produces_is_left_to_the_collect() -> None:
    split = _for("split", "tickets", "ticket", "missing", "groups")
    assert over_problem(_procedure(split, AGAIN, PARTS), PARTS, set()) == ""
