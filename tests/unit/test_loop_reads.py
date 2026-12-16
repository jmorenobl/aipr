import pytest

from aipr.loop_reads import until_problem
from aipr.model import Field, Loop, Procedure, Step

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
    return Loop("each", "", 2, False, ("judge",), "improve", 20, 12, form=form)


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
