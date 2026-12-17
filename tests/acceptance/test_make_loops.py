"""Acceptance tests of features/make_loops.feature."""

from pytest_bdd import scenario

FEATURE = "../../features/make_loops.feature"


@scenario(
    FEATURE,
    "The reference says how a loop is written, when it ends and how a check and its fix go in it",
)
def test_mkl_001() -> None: ...


@scenario(
    FEATURE, "The third example of the reference, a check and its fix in a Loop Until, validates"
)
def test_mkl_002() -> None: ...


@scenario(FEATURE, "The reference shows the script of the third example")
def test_mkl_003() -> None: ...


@scenario(
    FEATURE,
    "The third example runs: the loop ends at the check that passes, and the fix rewrote the tweet",
)
def test_mkl_004() -> None: ...


@scenario(
    FEATURE,
    "The third example at its cap: Else_Exit leaves by the exit line with a fix nothing checked",
)
def test_mkl_005() -> None: ...


@scenario(
    FEATURE,
    "The loop section closes the reference: its paragraphs, one procedure and one script, "
    "and nothing after it",
)
def test_mkl_006() -> None: ...
