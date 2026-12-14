"""Acceptance tests of features/until_run.feature."""

from pytest_bdd import scenario

FEATURE = "../../features/until_run.feature"


@scenario(FEATURE, "The loop ends right after the step whose answer meets a != condition")
def test_unr_001() -> None: ...


@scenario(
    FEATURE,
    "A condition that never holds fails the run at the cap, and the reason writes the condition",
)
def test_unr_002() -> None: ...


@scenario(
    FEATURE,
    "The loop's entry in the run file keeps the resolution of the test that ended it",
)
def test_unr_003() -> None: ...


@scenario(
    FEATURE,
    "A decision's answer that meets the condition but not the bar does not end the loop",
)
def test_unr_004() -> None: ...


@scenario(
    FEATURE,
    "The resolution of a decision's answer records the probability of the label "
    "the condition names",
)
def test_unr_005() -> None: ...


@scenario(
    FEATURE,
    "A probability equal to the bar never clears it, and Else_Exit leaves at the cap "
    "with the last resolution",
)
def test_unr_006() -> None: ...


@scenario(
    FEATURE,
    "A script's answer without a probability never clears a bar, so the loop fails at the cap",
)
def test_unr_007() -> None: ...


@scenario(
    FEATURE,
    "A script's answer whose probability is above the bar ends the loop at the first check",
)
def test_unr_008() -> None: ...


@scenario(FEATURE, "A condition that already holds at the head lets no pass run")
def test_unr_009() -> None: ...


@scenario(FEATURE, "An Until may compare an aggregation with false")
def test_unr_010() -> None: ...


@scenario(FEATURE, "A loop that fails at the cap keeps the resolution of its last test")
def test_unr_011() -> None: ...
