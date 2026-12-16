"""Acceptance tests of features/loop_items.feature."""

from pytest_bdd import scenario

FEATURE = "../../features/loop_items.feature"


@scenario(
    FEATURE,
    "The item of a For over a collected list may be named like the key that was collected",
)
def test_lit_001() -> None: ...


@scenario(
    FEATURE,
    "The item of a fold over a collected list may be named like the key that was collected",
)
def test_lit_002() -> None: ...


@scenario(
    FEATURE,
    "A For whose item is named like the key an earlier For collected "
    "runs one pass per collected value",
)
def test_lit_003() -> None: ...


@scenario(
    FEATURE,
    "A step after the loop may produce a key named like the item: "
    "the item is gone when the loop exits",
)
def test_lit_004() -> None: ...


@scenario(
    FEATURE,
    "An item named like a key an earlier Loop left in the state is duplicate_producer, "
    "and the message says For for a For",
)
def test_lit_005() -> None: ...


@scenario(
    FEATURE,
    "A key written after the loop, in a Loop around it, is there on the next pass: "
    "an item named like it is duplicate_producer",
)
def test_lit_006() -> None: ...


@scenario(FEATURE, "An item named like the list an earlier For collected is duplicate_producer")
def test_lit_007() -> None: ...


@scenario(FEATURE, "An item named like the item of the loop around it is duplicate_producer")
def test_lit_008() -> None: ...


@scenario(
    FEATURE,
    "A step of a For nested in the body that produces the item is duplicate_producer "
    "on its Produce, and the message says For",
)
def test_lit_009() -> None: ...


@scenario(
    FEATURE,
    "A key written after the loop, in a For around it, is gone on the next pass: "
    "the item may be named like it",
)
def test_lit_010() -> None: ...


@scenario(
    FEATURE,
    "A For nested in the body that collects into the name of the item is duplicate_producer "
    "on the nested header",
)
def test_lit_011() -> None: ...
