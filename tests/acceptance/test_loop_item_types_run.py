"""Acceptance tests of features/loop_item_types_run.feature."""

from pytest_bdd import scenario

FEATURE = "../../features/loop_item_types_run.feature"


@scenario(
    FEATURE,
    "A Route on the item takes, in each pass, the branch of that pass's answer",
)
def test_itr_001() -> None: ...


@scenario(
    FEATURE,
    "An Until on the item ends at its head for an item that holds, "
    "and runs the body for one that does not",
)
def test_itr_002() -> None: ...
