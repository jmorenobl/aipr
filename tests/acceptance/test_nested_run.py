"""Acceptance tests of features/nested_run.feature."""

from pytest_bdd import scenario

FEATURE = "../../features/nested_run.feature"


@scenario(FEATURE, "Each trace line inside nested loops carries the pass of every loop around it")
def test_nsr_001() -> None: ...


@scenario(
    FEATURE,
    "A run file entry inside nested loops lists the pass of every loop, outermost first",
)
def test_nsr_002() -> None: ...


@scenario(FEATURE, "A run file entry inside one loop lists that loop's pass too")
def test_nsr_003() -> None: ...


@scenario(
    FEATURE,
    "The prompt names every loop the step runs in, "
    "each followed by its last-pass line when it applies",
)
def test_nsr_004() -> None: ...


@scenario(
    FEATURE,
    "Each For pass inside a loop starts from the state of the outer pass, and its list is kept",
)
def test_nsr_005() -> None: ...


@scenario(FEATURE, "An outer Until is checked when the inner loop exits, not in the middle of it")
def test_nsr_006() -> None: ...


@scenario(
    FEATURE,
    "An inner Until whose answer already holds from an earlier outer pass runs no pass",
)
def test_nsr_007() -> None: ...


@scenario(
    FEATURE,
    "Each For pass runs its inner Until from scratch, and reads that pass's own iterations",
)
def test_nsr_008() -> None: ...


@scenario(
    FEATURE,
    "An inner loop that reaches its cap fails the run with the inner loop's reason",
)
def test_nsr_009() -> None: ...


@scenario(
    FEATURE,
    "The trace of a run an inner loop failed has the inner loop's failed line "
    "and no outer loop line",
)
def test_nsr_010() -> None: ...


@scenario(FEATURE, "The ticket-triage example runs, with a review loop inside the batch")
def test_nsr_011() -> None: ...


@scenario(
    FEATURE,
    "The trace of ticket-triage shows the review loop inside the first pass of the batch",
)
def test_nsr_012() -> None: ...


@scenario(FEATURE, "The dynamic-policy example runs, with a For inside the revise loop")
def test_nsr_013() -> None: ...


@scenario(
    FEATURE,
    "An outer Until that holds when the inner loop exits skips the rest of the outer pass",
)
def test_nsr_014() -> None: ...


@scenario(FEATURE, "The item of a For is read in every pass of a loop inside it")
def test_nsr_015() -> None: ...


@scenario(FEATURE, "Three loops deep, each trace line carries three passes")
def test_nsr_016() -> None: ...
