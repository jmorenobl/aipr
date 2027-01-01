"""Acceptance tests of features/pause_through_library.feature: aipr.api with pauses, in-process.

The ports of the library and the steps that run, answer and cancel through it live in conftest.py.
"""

from pytest_bdd import scenario

FEATURE = "../../features/pause_through_library.feature"


@scenario(FEATURE, "A paused run returns its pause, and the events tell what ran")
def test_pli_001() -> None: ...


@scenario(FEATURE, "An answer ends the run, and the events start at the answered step")
def test_pli_002() -> None: ...


@scenario(FEATURE, "The wait is told apart from the work")
def test_pli_003() -> None: ...


@scenario(FEATURE, "Of two answers to the same pause, the second is refused and changes nothing")
def test_pli_004() -> None: ...


@scenario(FEATURE, "The accepted answer is saved before any other step runs")
def test_pli_005() -> None: ...


@scenario(FEATURE, "A paused run is cancelled, and a late answer is refused")
def test_pli_006() -> None: ...


@scenario(FEATURE, "A store that cannot tell two answers apart is refused before the run starts")
def test_pli_007() -> None: ...


@scenario(FEATURE, "A cancel that comes after the answer changes nothing")
def test_pli_008() -> None: ...


@scenario(FEATURE, "The file store of aipr refuses the second answer too")
def test_pli_009() -> None: ...
