"""Acceptance tests of features/pause_for.feature: a pause inside a For, through the library."""

from pytest_bdd import scenario

FEATURE = "../../features/pause_for.feature"


@scenario(FEATURE, "The passes that do not wait end, and the others are asked together")
def test_pfo_001() -> None: ...


@scenario(FEATURE, "One wrong answer refuses them all")
def test_pfo_002() -> None: ...


@scenario(FEATURE, "Several tasks are answered by their index, not with one object")
def test_pfo_003() -> None: ...


@scenario(FEATURE, "The passes that wait at another step come in the next pause")
def test_pfo_004() -> None: ...


@scenario(FEATURE, "A pass that fails after an answer does not make anybody answer twice")
def test_pfo_005() -> None: ...


@scenario(FEATURE, "A pass that fails while another waits is run again before anybody is asked")
def test_pfo_006() -> None: ...


@scenario(FEATURE, "One pause asks for the passes that wait in a For inside another")
def test_pfo_007() -> None: ...
