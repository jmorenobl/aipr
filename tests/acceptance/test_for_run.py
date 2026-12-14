"""Acceptance tests of features/for_run.feature."""

from pytest_bdd import scenario

FEATURE = "../../features/for_run.feature"


@scenario(
    FEATURE,
    "A For loop runs one pass per item, in order, and Collect keeps one value per pass "
    "in that order",
)
def test_for_020() -> None: ...


@scenario(
    FEATURE,
    "Every pass starts from the state before the loop, and the passes' writes are gone after it",
)
def test_for_021() -> None: ...


@scenario(
    FEATURE,
    "After a For loop the state has the collected list, and neither the item nor what "
    "the passes wrote",
)
def test_for_022() -> None: ...


@scenario(FEATURE, "A For loop over an empty list runs no pass and collects an empty list")
def test_for_023() -> None: ...


@scenario(FEATURE, "A For loop over a list longer than its cap fails the run before any pass")
def test_for_024() -> None: ...


@scenario(
    FEATURE,
    "The agent in a For loop is told which pass it is on, and never that it is the last",
)
def test_for_025() -> None: ...


@scenario(
    FEATURE,
    "The trace of a For loop shows each pass and that it ended when the items ran out",
)
def test_for_026() -> None: ...


@scenario(
    FEATURE,
    "A step of a pass reads what an earlier step of the same pass wrote, and Collect keeps "
    "that pass's value",
)
def test_for_027() -> None: ...
