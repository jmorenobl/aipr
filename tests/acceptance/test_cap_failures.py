"""Acceptance tests of features/cap_failures.feature."""

from pytest_bdd import scenario

FEATURE = "../../features/cap_failures.feature"


@scenario(
    FEATURE,
    "A For over a list longer than its cap fails with loop_cap, "
    "and the failure names the loop, the cap and the count",
)
def test_cap_001() -> None: ...


@scenario(FEATURE, "A fold over a list longer than its cap fails the same way")
def test_cap_002() -> None: ...


@scenario(
    FEATURE,
    "A list too long for a loop inside a pass fails the run at that loop, "
    "after the passes that finished",
)
def test_cap_003() -> None: ...


@scenario(
    FEATURE,
    "A Loop Until that reaches its cap fails with loop_cap, and the count is the passes that ran",
)
def test_cap_004() -> None: ...


@scenario(FEATURE, "With Else_Exit the run goes on at the cap: no failure and no code")
def test_cap_005() -> None: ...
