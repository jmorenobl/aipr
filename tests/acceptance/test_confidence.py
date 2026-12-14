"""Acceptance tests of features/confidence.feature."""

from pytest_bdd import scenario

FEATURE = "../../features/confidence.feature"


@scenario(FEATURE, "A Route with a confidence check on a script's answer is valid")
def test_con_001() -> None: ...


@scenario(FEATURE, "A confidence below the bound takes the check's branch whatever the value")
def test_con_002() -> None: ...


@scenario(
    FEATURE,
    "A confidence equal to the bound is not below it, so the Route branches on the value",
)
def test_con_003() -> None: ...


@scenario(
    FEATURE,
    "An answer with no confidence takes the check's branch, and the record says it was absent",
)
def test_con_004() -> None: ...


@scenario(FEATURE, "The record of a check that fired below the bound has the confidence it read")
def test_con_005() -> None: ...


@scenario(FEATURE, "The record of a check that did not fire has no reason")
def test_con_006() -> None: ...


@scenario(FEATURE, "A confidence check on an agent's answer is refused")
def test_con_007() -> None: ...


@scenario(FEATURE, "A confidence check on an input of Start is refused")
def test_con_008() -> None: ...


@scenario(FEATURE, "A confidence check on an aggregation is refused")
def test_con_009() -> None: ...


@scenario(FEATURE, "A confidence check without a target is a syntax error")
def test_con_010() -> None: ...


@scenario(FEATURE, "A confidence check that goes to a step that does not exist is refused")
def test_con_011() -> None: ...


@scenario(FEATURE, "The text graph writes the confidence check before the branches")
def test_con_012() -> None: ...


@scenario(FEATURE, "The Mermaid graph draws the confidence check as a labelled edge")
def test_con_013() -> None: ...


@scenario(FEATURE, "A step that only a confidence check leads to is reachable")
def test_con_014() -> None: ...
