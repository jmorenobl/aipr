"""Acceptance tests of features/interrupted.feature: runs whose process died."""

from pytest_bdd import scenario

FEATURE = "../../features/interrupted.feature"


@scenario(FEATURE, "An interrupted run goes on from the step that was under way")
def test_cut_001() -> None: ...


@scenario(FEATURE, "An answer accepted before the run was interrupted is not asked again")
def test_cut_002() -> None: ...


@scenario(FEATURE, "A paused run was not interrupted, and still waits for its answers")
def test_cut_003() -> None: ...


@scenario(FEATURE, "aipr resume --interrupted goes on after the step that ended")
def test_cut_004() -> None: ...


@scenario(
    FEATURE, "Without --interrupted a run that says it is running is refused, and told how to go on"
)
def test_cut_005() -> None: ...


@scenario(FEATURE, "A run interrupted under a version that did not say what ended is refused")
def test_cut_006() -> None: ...


@scenario(FEATURE, "A position that sends a step where it cannot go is refused")
def test_cut_007() -> None: ...
