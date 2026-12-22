import pytest

from aipr.model import Field, Loop, Procedure, Step
from aipr.validation.loop_reads import (
    collect_problem,
    over_problem,
    until_problem,
    until_value_problem,
)

POLISH = Loop("polish", "ready", 3, False, ("improve", "judge"), "end", 30, 8)
MISSING = (
    "unavailable_key: ready is the Until of Loop polish "
    "but neither every path to the loop nor a pass of its body produces it"
)


def _procedure(producer: str, *inner: Loop) -> Procedure:
    steps = tuple(
        Step(name, "agent", produces=(Field("ready", "true_or_false"),) if name == producer else ())
        for name in ("improve", "judge", "review")
    )
    return Procedure("p", steps, (POLISH, *inner))


def _inner(form: str) -> Loop:
    return Loop("each", "", 2, False, ("judge",), "improve", 20, 12, form=form, parent="polish")


def _over(items: str, form: str = "for") -> Loop:
    return Loop("each", "", 3, False, ("note",), "end", 40, 30, form, items, "n")


def _listing(*around: Loop) -> Procedure:
    fields = (Field("tickets", "list"), Field("rows", "array"), Field("text", "string"))
    start = Step("s", "start", produces=fields)
    return Procedure("p", (start,), around)


OUTER = Loop("outer", "", 3, False, ("note",), "end", 50, 20, "for", "tickets", "group", into="all")
NOT_MINE = Loop("other", "", 3, False, ("x",), "end", 9, 5, "for", "tickets", "far")
HEAD = {"tickets", "rows", "all"}


@pytest.mark.parametrize(
    ("loop", "head_keys", "expected"),
    [
        pytest.param(_over("tickets"), HEAD, "", id="a list at the head"),
        pytest.param(_over("rows"), HEAD, "", id="array is the alias of list"),
        pytest.param(_over("all"), HEAD, "", id="an Into list at the head"),
        pytest.param(_over("group"), set(), "", id="the item of the loop around"),
        pytest.param(
            _over("far"),
            HEAD,
            "unknown_key: far is the list of For each but nothing produces it",
            id="the item of a loop not around",
        ),
        pytest.param(
            _over("n", "over"),
            HEAD,
            "unknown_key: n is the list of Loop each but nothing produces it",
            id="its own item",
        ),
        pytest.param(
            _over("index"),
            HEAD,
            "type_mismatch: index is the list of For each but it is not a list",
            id="a loop key",
        ),
        pytest.param(
            _over("text"),
            set(),
            "type_mismatch: text is the list of For each but it is not a list",
            id="not a list",
        ),
        pytest.param(
            _over("tickets"),
            set(),
            "unavailable_key: tickets is the list of For each "
            "but not every path to the loop produces it",
            id="a list missing at the head",
        ),
        pytest.param(
            _over("all"),
            set(),
            "unavailable_key: all is the list of For each "
            "but not every path to the loop produces it",
            id="an Into list missing at the head",
        ),
    ],
)
def test_over_needs_a_list_at_the_head(loop: Loop, head_keys: set[str], expected: str) -> None:
    around = Loop("outer", "", 3, False, ("note",), "end", 50, 20, "for", "tickets", "group")
    inner = Loop(
        loop.name, "", 3, False, ("note",), "", 40, 30, loop.form, loop.items, "n", parent="outer"
    )
    procedure = _listing(OUTER if loop.items != "group" else around, NOT_MINE, inner)
    assert over_problem(procedure, inner, head_keys) == expected


@pytest.mark.parametrize(
    ("until", "plain"),
    [
        pytest.param("all", True, id="an Into list"),
        pytest.param("group", True, id="the item of the loop around"),
        pytest.param("group.ready", True, id="a question through an item"),
        pytest.param("far", False, id="the item of a loop not around"),
        pytest.param("ready", False, id="any other key"),
    ],
)
def test_until_on_a_list_or_an_outer_item_is_a_plain_value(until: str, plain: bool) -> None:
    review = Loop("review", until, 2, False, ("note",), "end", 40, 30, parent="outer")
    procedure = _listing(OUTER, NOT_MINE, review)
    expected = (
        f"condition_on_plain_value: {until} is the Until of Loop review but it is a plain value"
    )
    assert until_value_problem(procedure, review) == (expected if plain else "")


@pytest.mark.parametrize(
    ("procedure", "head_keys", "expected"),
    [
        pytest.param(_procedure("review"), {"ready"}, "", id="every path to the loop"),
        pytest.param(_procedure("judge"), set(), "", id="a step of the body"),
        pytest.param(_procedure("judge", _inner("times")), set(), "", id="a nested Loop"),
        pytest.param(_procedure("judge", _inner("for")), set(), MISSING, id="a nested For"),
        pytest.param(_procedure("review"), set(), MISSING, id="only after the loop"),
    ],
)
def test_until_needs_its_key_at_the_head_or_from_a_pass(
    procedure: Procedure, head_keys: set[str], expected: str
) -> None:
    assert until_problem(procedure, POLISH, head_keys) == expected


@pytest.mark.parametrize(
    ("key", "pass_ends", "expected"),
    [
        pytest.param("ready", [{"ready"}], "", id="produced at every end"),
        pytest.param("replies", [{"replies"}], "", id="the Into list of a nested For"),
        pytest.param(
            "other",
            [{"other"}],
            "unknown_key: other is collected by For every but no step of its body produces it",
            id="no step of the body produces it",
        ),
        pytest.param(
            "ready",
            [{"ready"}, set()],
            "unavailable_key: ready is collected by For every but not every pass produces it",
            id="missing at one end",
        ),
    ],
)
def test_collect_needs_its_key_at_every_pass_end(
    key: str, pass_ends: list[set[str]], expected: str
) -> None:
    every = Loop("every", "", 3, False, ("note",), "end", 50, 20, "for", "q", "it", key, "all")
    nested = Loop(
        "each",
        "",
        3,
        False,
        ("note",),
        "",
        40,
        30,
        "for",
        "it",
        "t",
        into="replies",
        parent="every",
    )
    step = Step("note", "agent", produces=(Field("ready", "string"),))
    procedure = Procedure("p", (step,), (every, nested))
    assert collect_problem(procedure, every, pass_ends) == expected
