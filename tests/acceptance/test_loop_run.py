"""Acceptance tests of features/loop_run.feature."""

from pytest_bdd import scenario

FEATURE = "../../features/loop_run.feature"


@scenario(FEATURE, "A draft that passes the first check is published without a fix")
def test_lrn_001() -> None: ...


@scenario(FEATURE, "A failed check is fixed, and the next pass checks the fixed draft")
def test_lrn_002() -> None: ...


@scenario(FEATURE, "At its cap the loop fails the run, after a fix that no pass checks")
def test_lrn_003() -> None: ...


@scenario(FEATURE, "With Else_Exit the loop leaves by its exit line at the cap")
def test_lrn_004() -> None: ...


@scenario(FEATURE, "An answer that already holds when the loop is reached runs no pass")
def test_lrn_005() -> None: ...


@scenario(FEATURE, "The agent in a loop is told which pass it is on, and when it is the last")
def test_lrn_006() -> None: ...


@scenario(FEATURE, "The trace shows each pass and why the loop ended")
def test_lrn_007() -> None: ...


@scenario(FEATURE, "The trace of a run that reached the cap says so")
def test_lrn_008() -> None: ...


@scenario(FEATURE, "The trace says why a loop with Else_Exit ended")
def test_lrn_009() -> None: ...


@scenario(FEATURE, "A loop that runs no pass is in the trace with no iterations")
def test_lrn_010() -> None: ...


@scenario(FEATURE, "The run file keeps the last value of each key and no loop key")
def test_lrn_011() -> None: ...


@scenario(FEATURE, "A run that failed at the cap keeps its last state and no loop key")
def test_lrn_012() -> None: ...
