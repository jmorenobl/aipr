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


@scenario(FEATURE, "A check that does not exist is rejected before anything runs")
def test_gat_007() -> None: ...


@scenario(FEATURE, "A judge that is not a command is rejected")
def test_gat_008() -> None: ...


@scenario(FEATURE, "An aipr.toml whose steps table has the wrong shape is rejected")
def test_gat_009() -> None: ...


@scenario(FEATURE, "A judge command with an unclosed quote is rejected")
def test_gat_010() -> None: ...


@scenario(FEATURE, "An aipr.toml that is not TOML is a syntax error")
def test_gat_011() -> None: ...


@scenario(FEATURE, "A check path that climbs out of the folder is unsafe_path")
def test_gat_012() -> None: ...


@scenario(FEATURE, "A judge that cannot start fails the step and keeps the attempts made")
def test_gat_013() -> None: ...


@scenario(FEATURE, "A judge that cannot start fails the run with the code server")
def test_gat_014() -> None: ...


@scenario(
    FEATURE,
    "Criteria with no judge to read them are not valid, so they are not skipped in silence",
)
def test_gat_015() -> None: ...
