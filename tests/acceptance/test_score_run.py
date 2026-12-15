"""Acceptance tests of features/score_run.feature."""

from pytest_bdd import scenario

FEATURE = "../../features/score_run.feature"


@scenario(
    FEATURE,
    "The request carries the rubric as an array in the order of the levels, "
    "with the level itself where it has no criterion",
)
def test_scr_001() -> None: ...


@scenario(
    FEATURE,
    "A score answer speaks labels and keeps the model's score and confidence as given",
)
def test_scr_002() -> None: ...


@scenario(
    FEATURE,
    "The value of a score answer is its most probable level, not the level nearest its score",
)
def test_scr_003() -> None: ...


@scenario(
    FEATURE,
    "When two levels are the most probable, the value is the first of them in the order "
    "of the levels",
)
def test_scr_004() -> None: ...


@scenario(FEATURE, "A reply of another type to a score question fails the step")
def test_scr_005() -> None: ...


@scenario(FEATURE, "A score reply whose probabilities do not match the levels fails the step")
def test_scr_006() -> None: ...


@scenario(FEATURE, "A Route on a decision's score answer branches on the label of its value")
def test_scr_007() -> None: ...


@scenario(
    FEATURE, "A Route's confidence check on a score answer reads the confidence the model gave"
)
def test_scr_008() -> None: ...


@scenario(
    FEATURE,
    "An Until with != on a score answer takes one minus the probability of the level it names",
)
def test_scr_009() -> None: ...


@scenario(
    FEATURE, "An aggregation over a score answer takes the probability of the level it compares"
)
def test_scr_010() -> None: ...


@scenario(FEATURE, "A script's bare level for a score key is stored as an answer object")
def test_scr_011() -> None: ...


@scenario(FEATURE, "A script's measured score answer is kept whole, and its confidence can be read")
def test_scr_012() -> None: ...


@scenario(FEATURE, "A script's level outside the rubric fails the step and says why")
def test_scr_013() -> None: ...


@scenario(
    FEATURE, "A script's score answer object with a field a score does not have fails the step"
)
def test_scr_014() -> None: ...


@scenario(
    FEATURE,
    "An agent's bare level for a score key is stored as an answer object and drives the Route",
)
def test_scr_015() -> None: ...


@scenario(
    FEATURE,
    "An agent's score answer object with a field beside value is rejected and asked again "
    "with the reason",
)
def test_scr_016() -> None: ...


@scenario(FEATURE, "A script that writes a level's number instead of its label fails the step")
def test_scr_017() -> None: ...


@scenario(FEATURE, "A score reply without its expected level as a number fails the step")
def test_scr_018() -> None: ...
