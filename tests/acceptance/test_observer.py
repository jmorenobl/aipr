"""Acceptance tests of features/observer.feature: the events of a run seen through the library.

The steps live in conftest.py: they share the in-memory ports of the other library features.
"""

from pytest_bdd import scenario

FEATURE = "../../features/observer.feature"


@scenario(FEATURE, "The events tell the run in order")
def test_obs_001() -> None: ...


@scenario(FEATURE, "When a step is told as finished, the run file already has it")
def test_obs_002() -> None: ...


@scenario(FEATURE, "An answer that is not JSON is rejected by the type gate")
def test_obs_003() -> None: ...


@scenario(FEATURE, "A check that rejects is named")
def test_obs_004() -> None: ...


@scenario(FEATURE, "A judge that rejects is named")
def test_obs_005() -> None: ...


@scenario(FEATURE, "An agent that does not run fails the step without an attempt event")
def test_obs_006() -> None: ...


@scenario(FEATURE, "The events of a step in a loop say the pass")
def test_obs_007() -> None: ...


@scenario(FEATURE, "An observer that raises stops the run")
def test_obs_008() -> None: ...


@scenario(FEATURE, "The trace of a run does not change with the gate the run file names")
def test_obs_009() -> None: ...
