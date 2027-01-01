"""Acceptance tests of features/pause.feature: a run that pauses for an answer from outside."""

from pytest_bdd import scenario

FEATURE = "../../features/pause.feature"


@scenario(FEATURE, "A step marked with pause stops the run and does not ask the agent")
def test_pau_001() -> None: ...


@scenario(FEATURE, "The answer goes in the state and the run goes on to its end")
def test_pau_002() -> None: ...


@scenario(FEATURE, "A run with no agent command pauses at every Task_Agent")
def test_pau_003() -> None: ...


@scenario(FEATURE, "The trace of a paused run shows what ran and what waits")
def test_pau_004() -> None: ...


@scenario(
    FEATURE,
    "The trace of an answered run says which answer came from outside and who gave it",
)
def test_pau_005() -> None: ...


@scenario(FEATURE, "A task in a loop with a cap says whether its pass is the last")
def test_pau_006() -> None: ...


@scenario(FEATURE, "A pause that is not true or false is not valid")
def test_pau_007() -> None: ...


@scenario(
    FEATURE,
    "A key that a step of aipr.toml does not have is not valid, so a misspelt pause is not ignored",
)
def test_pau_008() -> None: ...


@scenario(FEATURE, "A run that can pause is not recorded for the AIP console")
def test_pau_009() -> None: ...


@scenario(FEATURE, "A procedure that pauses is not benched")
def test_pau_010() -> None: ...
