"""Acceptance tests of features/gates.feature."""

from pytest_bdd import scenario

FEATURE = "../../features/gates.feature"


@scenario(FEATURE, "An answer that passes the checks is accepted")
def test_gat_001() -> None: ...


@scenario(FEATURE, "An answer that fails a check goes back to the agent with the reason")
def test_gat_002() -> None: ...


@scenario(FEATURE, "The judge only runs when the checks pass")
def test_gat_003() -> None: ...


@scenario(FEATURE, "A judge that rejects sends its reason back to the agent")
def test_gat_004() -> None: ...


@scenario(FEATURE, "The attempts of the gates are bounded by max_attempts")
def test_gat_005() -> None: ...


@scenario(FEATURE, "aipr.toml naming a step that is not a Task_Agent is refused")
def test_gat_006() -> None: ...
