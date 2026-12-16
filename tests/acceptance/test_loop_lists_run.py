"""Acceptance tests of features/loop_lists_run.feature."""

from pytest_bdd import scenario

FEATURE = "../../features/loop_lists_run.feature"


@scenario(
    FEATURE,
    "A For over the item of the For around it runs one pass per element, "
    "and the outer For collects each inner list",
)
def test_llr_001() -> None: ...


@scenario(FEATURE, "An item that is not a list fails the run at the loop that goes over it")
def test_llr_002() -> None: ...


@scenario(
    FEATURE,
    "An item longer than the cap of the loop that goes over it "
    "fails the run before that loop's first pass",
)
def test_llr_003() -> None: ...


@scenario(
    FEATURE,
    "A Loop over the Into list of an earlier For takes one collected value per pass, in order",
)
def test_llr_004() -> None: ...
