"""Acceptance tests of features/until_head.feature."""

from pytest_bdd import scenario

FEATURE = "../../features/until_head.feature"


@scenario(
    FEATURE,
    "An Until on an input of Start may end at its head: a key only the body writes, "
    "read after the loop, is unavailable_key",
)
def test_uhd_001() -> None: ...


@scenario(
    FEATURE,
    "An Until on a question of a decision taken before the loop may end at its head: "
    "the check belongs inside the loop",
)
def test_uhd_002() -> None: ...


@scenario(
    FEATURE,
    "An answer that only one arm of a Route produces before the loop is enough: "
    "the Until may end at its head on that path",
)
def test_uhd_003() -> None: ...


@scenario(
    FEATURE,
    "A run that ends the loop at its head keeps the keys from before the loop and the "
    "loop's iterations, and End may name a key only the body writes",
)
def test_uhd_004() -> None: ...


@scenario(
    FEATURE,
    "The answer itself is readable after the loop: a run that ends the loop at its head "
    "has it, and every pass of the body writes it",
)
def test_uhd_005() -> None: ...


@scenario(
    FEATURE,
    "A For that collects a key only the body of an Until inside it writes is "
    "unavailable_key, on the For: a pass may end the Until at its head",
)
def test_uhd_006() -> None: ...


@scenario(
    FEATURE,
    "A loop Over a list only the body of an earlier Until writes is unavailable_key, "
    "on the loop's line, when that Until may end at its head",
)
def test_uhd_007() -> None: ...


@scenario(
    FEATURE,
    "An Until on the item of the loop around it may always end at its head: "
    "every pass holds the item",
)
def test_uhd_008() -> None: ...


@scenario(
    FEATURE,
    "On a later pass of a Loop around it, an Until whose answer only its own body writes "
    "ends at its head with what that body wrote: its keys stay available",
)
def test_uhd_009() -> None: ...


@scenario(
    FEATURE,
    "A later pass of a Loop around it may bring the answer from another arm: "
    "the Until may end at its head with its body never run",
)
def test_uhd_010() -> None: ...


@scenario(
    FEATURE,
    "A pass of a For around it brings nothing of another pass: the answer another arm "
    "wrote is not there, and the Until runs its body",
)
def test_uhd_011() -> None: ...


@scenario(
    FEATURE,
    "Two Untils in a row that may both end at their heads: a key each body writes "
    "is unavailable_key after the second",
)
def test_uhd_012() -> None: ...


@scenario(
    FEATURE,
    "A fold that is the whole pass of a For: a later pass of the fold still brings the "
    "answer another arm wrote, whatever the next pass of the For starts with",
)
def test_uhd_013() -> None: ...


@scenario(
    FEATURE,
    "An Until that is the whole pass of a Loop may end every pass at its head: "
    "its keys are unavailable_key after the Loop around it",
)
def test_uhd_014() -> None: ...


@scenario(
    FEATURE,
    "A key the path that brings the answer wrote too is readable after the loop: every "
    "run that ends the loop at its head has it, and every pass of the body writes it",
)
def test_uhd_015() -> None: ...


@scenario(
    FEATURE,
    "An Until on the item of a loop two levels out may always end at its head too: "
    "every pass of every loop inside holds the item",
)
def test_uhd_016() -> None: ...


@scenario(
    FEATURE,
    "An answer only a pass of a For before the loop wrote is gone when the loop is "
    "reached: the Until runs its body, and its keys stay available",
)
def test_uhd_017() -> None: ...
