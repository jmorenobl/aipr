"""Acceptance tests of features/loop_words.feature."""

from pytest_bdd import scenario

FEATURE = "../../features/loop_words.feature"


@scenario(
    FEATURE,
    "A For without an exit line is missing_loop_exit, named For, "
    "and the message says what the line is",
)
def test_lwd_001() -> None: ...


@scenario(
    FEATURE, "A nested Loop without an exit line is named Loop, and its exit line may be Continue"
)
def test_lwd_002() -> None: ...


@scenario(FEATURE, "A For with no steps is empty_loop, named For")
def test_lwd_003() -> None: ...


@scenario(FEATURE, "An End inside the body of a For is end_in_loop, named For")
def test_lwd_004() -> None: ...


@scenario(
    FEATURE,
    "Continue as the exit line of a For that is not nested is continue_outside_loop, named For",
)
def test_lwd_005() -> None: ...
