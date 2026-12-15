"""Acceptance tests of features/loop_keys_run.feature."""

from pytest_bdd import scenario

FEATURE = "../../features/loop_keys_run.feature"


@scenario(
    FEATURE,
    "A step reads its loop's pass by the loop's name, counted from 0, under the name index",
)
def test_lkr_001() -> None: ...


@scenario(FEATURE, "A script in a loop body gets bare index on its stdin")
def test_lkr_002() -> None: ...


@scenario(
    FEATURE,
    "A loop read whole holds only its index inside its body and only its iterations "
    "after it, and End returns it",
)
def test_lkr_003() -> None: ...


@scenario(FEATURE, "A prompt template names loop keys without reading them")
def test_lkr_004() -> None: ...


@scenario(FEATURE, "Bare iterations is the count of the last loop that exited")
def test_lkr_005() -> None: ...


@scenario(FEATURE, "Bare iterations after a Route is the count of the loop the run took")
def test_lkr_006() -> None: ...


@scenario(FEATURE, "Bare iterations after an Until loop that exited at its head is 0")
def test_lkr_007() -> None: ...


@scenario(
    FEATURE,
    "A step inside two loops reads each pass by its loop's name, "
    "and an inner loop that runs again has only its index",
)
def test_lkr_008() -> None: ...


@scenario(
    FEATURE,
    "Bare index is the innermost loop's pass, and the enclosing pass's again "
    "once the inner loop exits",
)
def test_lkr_009() -> None: ...


@scenario(FEATURE, "In a For, index is the position of the item")
def test_lkr_010() -> None: ...


@scenario(
    FEATURE,
    "A For pass does not see loops another pass exited, and after the For, "
    "iterations is the For's own",
)
def test_lkr_011() -> None: ...


@scenario(FEATURE, "A Decide in a For reads index, and its question names the For's pass")
def test_lkr_012() -> None: ...


@scenario(
    FEATURE,
    "Loop keys stay out of the run's state, and the trace records them as what the step read",
)
def test_lkr_013() -> None: ...


@scenario(FEATURE, "End reads a loop the run went around, and the result does not carry it")
def test_lkr_014() -> None: ...
