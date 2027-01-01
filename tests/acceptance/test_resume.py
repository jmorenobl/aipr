"""Acceptance tests of features/resume.feature: aipr resume called in-process."""

from pytest_bdd import scenario

FEATURE = "../../features/resume.feature"


@scenario(
    FEATURE,
    "A resumed run runs the failed step again and ends, without running the steps before it",
)
def test_rsm_001() -> None: ...


@scenario(FEATURE, "The trace of a resumed run keeps the failed step and adds what ran after it")
def test_rsm_002() -> None: ...


@scenario(FEATURE, "The JSON trace of a resumed run says what it was resumed from")
def test_rsm_003() -> None: ...


@scenario(FEATURE, "The JSON trace of a run nobody resumed has no resumes")
def test_rsm_004() -> None: ...


@scenario(
    FEATURE,
    "The step starts over, with all its attempts and without the reason of the rejection before",
)
def test_rsm_005() -> None: ...


@scenario(FEATURE, "A script that fails again when the run is resumed fails the run again")
def test_rsm_006() -> None: ...


@scenario(FEATURE, "A run resumed twice ends, and says both failures it was resumed from")
def test_rsm_007() -> None: ...


@scenario(FEATURE, "A run goes on with the aipr.toml of now, and says which one it had before")
def test_rsm_008() -> None: ...


@scenario(FEATURE, "A run that had no decision model goes on once aipr.toml names one")
def test_rsm_009() -> None: ...


@scenario(FEATURE, "A run resumed with no agent command pauses at the step it stopped at")
def test_rsm_050() -> None: ...
