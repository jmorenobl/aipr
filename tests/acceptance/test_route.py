"""Acceptance tests of features/route.feature."""

from pytest_bdd import scenario

FEATURE = "../../features/route.feature"


@scenario(FEATURE, "A branch for a value an agent's choice cannot take is unknown_label")
def test_rou_001() -> None: ...


@scenario(FEATURE, "The number of a level is not a value of a script's score")
def test_rou_002() -> None: ...


@scenario(
    FEATURE,
    "A misspelt branch on an input is unknown_label, without the missing_branch it causes",
)
def test_rou_003() -> None: ...


@scenario(FEATURE, "A branch for a value an aggregation cannot take is unknown_label")
def test_rou_004() -> None: ...


@scenario(
    FEATURE,
    "yes and no are not the values of an agent's true_or_false answer, and are reported once",
)
def test_rou_005() -> None: ...


@scenario(
    FEATURE,
    "Several wrong branches on a decision's answer are one unknown_label that lists them",
)
def test_rou_006() -> None: ...


@scenario(
    FEATURE,
    "A wrong branch on a decision's true_or_false answer hides the missing_branch it causes",
)
def test_rou_007() -> None: ...


@scenario(FEATURE, "TRUE is not a value of a script's true_or_false answer")
def test_rou_008() -> None: ...


@scenario(FEATURE, "A label written in another case is not the label")
def test_rou_009() -> None: ...


@scenario(FEATURE, "A Route on an agent's true_or_false answer needs a branch for false")
def test_rou_010() -> None: ...


@scenario(
    FEATURE,
    "A confidence check is not a branch of a Route on a script's true_or_false answer",
)
def test_rou_011() -> None: ...


@scenario(FEATURE, "A Route on a true_or_false input needs a branch for true")
def test_rou_012() -> None: ...


@scenario(FEATURE, "A missing branch is reported, not the step it leaves unreached")
def test_rou_013() -> None: ...


@scenario(FEATURE, "A Route with no branch at all lacks every branch")
def test_rou_014() -> None: ...


@scenario(FEATURE, "A Route on an agent's plain string is condition_on_plain_value")
def test_rou_015() -> None: ...


@scenario(
    FEATURE,
    "A Route on a boolean input is condition_on_plain_value, even with true and false branches",
)
def test_rou_016() -> None: ...


@scenario(FEATURE, "A Route reads the answer and no further: its value is a plain string")
def test_rou_017() -> None: ...


@scenario(
    FEATURE,
    "A Route on the list a For collected from answers is condition_on_plain_value",
)
def test_rou_018() -> None: ...


@scenario(FEATURE, "A Route on the item of a loop is condition_on_plain_value")
def test_rou_019() -> None: ...


@scenario(
    FEATURE,
    "A choice declared without labels is question_labels, not the unknown_label of the Route on it",
)
def test_rou_020() -> None: ...


@scenario(FEATURE, "A Route does not read the confidence of a decision's answer")
def test_rou_021() -> None: ...
