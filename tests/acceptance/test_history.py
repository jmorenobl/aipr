"""Acceptance tests of features/history.feature."""

from pytest_bdd import scenario

FEATURE = "../../features/history.feature"


@scenario(FEATURE, "A Decide with History true is valid")
def test_his_001() -> None: ...


@scenario(FEATURE, "A Decide with History false asks the model as a Decide without History does")
def test_his_002() -> None: ...


@scenario(FEATURE, "Anything but true or false after History is a syntax error on its line")
def test_his_003() -> None: ...


@scenario(
    FEATURE,
    "With History true the model receives the keys the step reads and the run so far, "
    "inside the state",
)
def test_his_004() -> None: ...


@scenario(
    FEATURE, "The run file says the history was sent, and the history does not enter the state"
)
def test_his_005() -> None: ...


@scenario(
    FEATURE, "A pass of a For sees what came before the For and its own pass, never another pass"
)
def test_his_006() -> None: ...


@scenario(
    FEATURE, "A step after a For sees every pass of it, in order, and no entry for the For itself"
)
def test_his_007() -> None: ...


@scenario(
    FEATURE,
    "A pass of a Loop sees the passes before it, with their answers as answer objects",
)
def test_his_008() -> None: ...


@scenario(
    FEATURE,
    "A Decide right after Start sees only the Start entry, with no timings and nothing "
    "but its six keys",
)
def test_his_009() -> None: ...


@scenario(
    FEATURE,
    "true and false after History are values, not keywords, so History TRUE is a syntax error",
)
def test_his_010() -> None: ...


@scenario(
    FEATURE,
    "A pass of a For inside a Loop sees the earlier runs of that For, and not its sibling pass",
)
def test_his_011() -> None: ...
