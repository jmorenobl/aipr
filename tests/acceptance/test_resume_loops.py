"""Acceptance tests of features/resume_loops.feature: a run that failed inside a loop."""

from pytest_bdd import scenario

FEATURE = "../../features/resume_loops.feature"


@scenario(FEATURE, "A Loop Until goes on in the pass it failed in, with its count")
def test_rsm_020() -> None: ...


@scenario(FEATURE, "The passes before the failure count for the cap of the loop")
def test_rsm_021() -> None: ...


@scenario(FEATURE, "A Loop Times runs the passes that were left")
def test_rsm_022() -> None: ...


@scenario(
    FEATURE,
    "A Loop Over goes on with the item it failed on, over the list it read when it began",
)
def test_rsm_023() -> None: ...


@scenario(
    FEATURE,
    "A For keeps what it had collected, and every pass left starts from the state before the loop",
)
def test_rsm_024() -> None: ...


@scenario(FEATURE, "A For that fails in two of its passes is resumed twice")
def test_rsm_025() -> None: ...


@scenario(FEATURE, "A run that failed in a Loop inside a For goes on in the pass of both")
def test_rsm_026() -> None: ...


@scenario(FEATURE, "A For inside a For keeps the lists both had collected")
def test_rsm_027() -> None: ...


@scenario(
    FEATURE,
    "A step after two loops reads how many passes each ran, and which loop was the last",
)
def test_rsm_028() -> None: ...


@scenario(
    FEATURE,
    "The passes of a For left after a resume see the loops that had exited before it, and no other",
)
def test_rsm_029() -> None: ...


@scenario(
    FEATURE,
    "A Decide with History true after a resume sends the history of a run that did not fail",
)
def test_rsm_030() -> None: ...


@scenario(FEATURE, "A Loop Until is not tested again at the head of the pass it is resumed in")
def test_rsm_031() -> None: ...
