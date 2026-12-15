"""Acceptance tests of features/score.feature."""

from pytest_bdd import scenario

FEATURE = "../../features/score.feature"


@scenario(
    FEATURE,
    "A Decide with a score question, criteria and a Route with a branch per level is valid",
)
def test_sco_001() -> None: ...


@scenario(FEATURE, "A score question with fewer than two levels is refused on its line")
def test_sco_002() -> None: ...


@scenario(FEATURE, "A score question that lists a level twice is refused on its line")
def test_sco_003() -> None: ...


@scenario(
    FEATURE,
    "A criterion for a level the score question does not have is refused on the criterion's line",
)
def test_sco_004() -> None: ...


@scenario(FEATURE, "A Route on a decision's score answer needs a branch for every level")
def test_sco_005() -> None: ...


@scenario(
    FEATURE,
    "A Route branch that names a level by its number is refused, because a score speaks labels",
)
def test_sco_006() -> None: ...


@scenario(
    FEATURE,
    "Reading the score field of a score answer is refused, because its fields are "
    "value and confidence",
)
def test_sco_007() -> None: ...


@scenario(FEATURE, "Reading the value and the confidence of a score answer is valid")
def test_sco_008() -> None: ...


@scenario(
    FEATURE,
    "An Until on a decision's score answer without a comparison is comparison_required",
)
def test_sco_009() -> None: ...


@scenario(
    FEATURE,
    "An Until that compares a decision's score answer with something that is not a level "
    "is unknown_label",
)
def test_sco_010() -> None: ...


@scenario(
    FEATURE,
    "An Until that compares a decision's score answer with a level and a bar is valid",
)
def test_sco_011() -> None: ...


@scenario(
    FEATURE,
    "A whole decision with a score question, aggregated without a comparison, "
    "is comparison_required",
)
def test_sco_012() -> None: ...


@scenario(
    FEATURE,
    "Aggregations over one score answer and over a score question through a list of "
    "decisions are valid",
)
def test_sco_013() -> None: ...


@scenario(
    FEATURE,
    "An aggregation that compares a score answer with something that is not a level "
    "is unknown_label",
)
def test_sco_014() -> None: ...


@scenario(
    FEATURE,
    "A script's score key in an Until with a comparison and a bar, and in a Route with "
    "a branch per level, is valid",
)
def test_sco_015() -> None: ...


@scenario(
    FEATURE,
    "An Until on a script's score key without a comparison is comparison_required",
)
def test_sco_016() -> None: ...


@scenario(FEATURE, "A Route on a script's score key needs a branch for every level")
def test_sco_017() -> None: ...


@scenario(FEATURE, "A confidence check on an agent's score answer is refused")
def test_sco_018() -> None: ...


@scenario(FEATURE, "A probability bar on a score input of Start is refused")
def test_sco_019() -> None: ...


@scenario(FEATURE, "A score key declared without levels is refused on its Produce line")
def test_sco_020() -> None: ...


@scenario(FEATURE, "A choice input of Start with one label is refused on its line")
def test_sco_021() -> None: ...


@scenario(FEATURE, "Labels on a key of a type that takes none are refused on its line")
def test_sco_022() -> None: ...


@scenario(FEATURE, "A score key that lists a level twice is refused on its Produce line")
def test_sco_023() -> None: ...


@scenario(
    FEATURE,
    "An aggregation over a script's score key without a comparison is comparison_required",
)
def test_sco_024() -> None: ...
