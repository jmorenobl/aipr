"""Acceptance tests of features/resume_through_library.feature: aipr.api.resume in-process.

The ports of the library and the steps that run and resume through it live in conftest.py.
"""

from pytest_bdd import scenario

FEATURE = "../../features/resume_through_library.feature"


@scenario(FEATURE, "A resumed run ends, and the observer is told only what the resume did")
def test_rsm_060() -> None: ...


@scenario(FEATURE, "The run file given to resume is not changed")
def test_rsm_061() -> None: ...


@scenario(FEATURE, "A cancelled run is resumed at the step it did not start")
def test_rsm_062() -> None: ...


@scenario(FEATURE, "A step cancelled between two attempts runs again when the run is resumed")
def test_rsm_063() -> None: ...


@scenario(FEATURE, "A run cancelled before its first step is resumed from its start")
def test_rsm_064() -> None: ...


@scenario(FEATURE, "A resume cancelled before its first step can be resumed again")
def test_rsm_065() -> None: ...


@scenario(FEATURE, "A run cancelled inside a For goes on in the pass it had not started")
def test_rsm_066() -> None: ...


@scenario(FEATURE, "Options that name another run are refused")
def test_rsm_067() -> None: ...


@scenario(
    FEATURE,
    "A run that an exception stopped is still running for its run file, and is refused",
)
def test_rsm_068() -> None: ...


@scenario(FEATURE, "A resume without the judge a step needs is refused, as a run is")
def test_rsm_069() -> None: ...


@scenario(FEATURE, "The AIP record of a resumed run has each step that ended once")
def test_rsm_070() -> None: ...


@scenario(FEATURE, "A resume saves nothing before its first step ends")
def test_rsm_071() -> None: ...
