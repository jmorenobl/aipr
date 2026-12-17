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
