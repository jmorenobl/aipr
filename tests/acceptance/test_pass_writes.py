"""Acceptance tests of features/pass_writes.feature."""

from pytest_bdd import scenario

FEATURE = "../../features/pass_writes.feature"


@scenario(
    FEATURE,
    "A step after a For may produce a key only a pass of that For wrote, "
    "also the key the For collected",
)
def test_pwr_001() -> None: ...


@scenario(
    FEATURE,
    "A step of a For pass may produce a key only a pass of a For nested before it wrote",
)
def test_pwr_002() -> None: ...


@scenario(
    FEATURE,
    "In a Loop around the For the step after it may produce that key too: "
    "the next pass of the For's body rewrites a key from before the For",
)
def test_pwr_003() -> None: ...


@scenario(
    FEATURE,
    "A Loop is not a For: a step of a For pass that produces a key the body of a Loop "
    "nested before it wrote is duplicate_producer",
)
def test_pwr_004() -> None: ...


@scenario(
    FEATURE,
    "The key a step after a For produces is that step's: "
    "the result carries it beside the collected list",
)
def test_pwr_005() -> None: ...


@scenario(
    FEATURE,
    "A key written after the item's loop in a pass of a For is gone when a later pass "
    "of the Loop around that For reaches the loop: the item may be named like it",
)
def test_pwr_006() -> None: ...


@scenario(
    FEATURE,
    "A list collected after the item's loop in a pass of a For is gone the same way: "
    "the item may be named like it",
)
def test_pwr_007() -> None: ...


@scenario(
    FEATURE,
    "A key written after the item's loop in a pass of a fold is there on the fold's "
    "next pass: an item named like it is duplicate_producer",
)
def test_pwr_008() -> None: ...


@scenario(
    FEATURE,
    "A step after a For may produce a key the body of a Loop inside that For's pass "
    "wrote: the pass took it along",
)
def test_pwr_009() -> None: ...


@scenario(
    FEATURE,
    "Inside one pass of the For a Loop around the item's loop and the later step goes "
    "round with the key: an item named like it is duplicate_producer",
)
def test_pwr_010() -> None: ...
