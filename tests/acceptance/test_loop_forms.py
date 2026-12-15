"""Acceptance tests of features/loop_forms.feature."""

from pytest_bdd import scenario

FEATURE = "../../features/loop_forms.feature"


@scenario(
    FEATURE,
    "A counted loop runs its body exactly n times, each pass on the last pass's work",
)
def test_lfm_001() -> None: ...


@scenario(
    FEATURE,
    "The agent in a counted loop is told which pass it is on, and when it is the last",
)
def test_lfm_002() -> None: ...


@scenario(FEATURE, "The trace of a counted loop shows each pass and that it ended by its count")
def test_lfm_003() -> None: ...


@scenario(FEATURE, "A fold runs one pass per item, in order, each pass on the last pass's work")
def test_lfm_004() -> None: ...


@scenario(FEATURE, "A fold over an empty list runs no pass")
def test_lfm_005() -> None: ...


@scenario(FEATURE, "A fold over a list longer than its cap fails the run before any pass")
def test_lfm_006() -> None: ...


@scenario(FEATURE, "The trace of a fold as long as its cap says it ended when the items ran out")
def test_lfm_007() -> None: ...


@scenario(FEATURE, "The trace of a fold over too long a list shows the loop failed before any pass")
def test_lfm_008() -> None: ...


@scenario(FEATURE, "The item of a fold is not left in the state after the loop")
def test_lfm_009() -> None: ...


@scenario(FEATURE, "A Route in a loop body may end the pass with Continue")
def test_lfm_010() -> None: ...


@scenario(FEATURE, "A counted loop of zero passes has no cap")
def test_lfm_011() -> None: ...


@scenario(FEATURE, "A counted loop takes no Else_Exit")
def test_lfm_012() -> None: ...


@scenario(FEATURE, "A fold without At_Most has no cap")
def test_lfm_013() -> None: ...


@scenario(FEATURE, "A fold over a key nothing produces is rejected")
def test_lfm_014() -> None: ...


@scenario(FEATURE, "A fold over a key that is not a list is rejected")
def test_lfm_015() -> None: ...


@scenario(FEATURE, "The item of a fold cannot be read after the loop")
def test_lfm_016() -> None: ...


@scenario(FEATURE, "A step in a fold may not produce the item")
def test_lfm_017() -> None: ...


@scenario(FEATURE, "A fold item may not share its name with another key")
def test_lfm_018() -> None: ...


@scenario(FEATURE, "A run that fails inside a fold keeps the item out of its state")
def test_lfm_020() -> None: ...


@scenario(FEATURE, "A counted loop may also carry At_Most, and the graph shows it by its count")
def test_lfm_021() -> None: ...


@scenario(
    FEATURE,
    "A counted loop runs exactly its count of passes even when its At_Most is smaller",
)
def test_lfm_022() -> None: ...


@scenario(FEATURE, "A counted loop with At_Most still takes no Else_Exit")
def test_lfm_023() -> None: ...
