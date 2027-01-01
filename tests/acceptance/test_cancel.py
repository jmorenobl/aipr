"""Acceptance tests of features/cancel.feature: a run asked to stop through the library.

The steps live in conftest.py: other features talk to the library the same way.
"""

from pytest_bdd import scenario

FEATURE = "../../features/cancel.feature"


@scenario(FEATURE, "A run cancelled during a step ends after it, without starting the next one")
def test_can_001() -> None: ...


@scenario(FEATURE, "A run cancelled before it starts runs no step and still leaves its run file")
def test_can_002() -> None: ...


@scenario(FEATURE, "Bad inputs are refused even when the run is already cancelled")
def test_can_003() -> None: ...


@scenario(FEATURE, "A cancelled step makes no new attempt and keeps the ones it made")
def test_can_004() -> None: ...


@scenario(FEATURE, "A run cancelled inside a loop starts no other pass")
def test_can_005() -> None: ...


@scenario(FEATURE, "A run cancelled while its last step ends is done")
def test_can_006() -> None: ...


@scenario(
    FEATURE,
    "A step rejected at its last attempt failed, even when the run is already cancelled",
)
def test_can_007() -> None: ...


@scenario(FEATURE, "A call the caller stops cancels the step, and a resume asks it again")
def test_can_008() -> None: ...


@scenario(
    FEATURE, "A judge the caller stops cancels the step, which keeps the answer it was judging"
)
def test_can_009() -> None: ...
