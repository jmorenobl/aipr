"""Acceptance tests of features/until.feature."""

from pytest_bdd import scenario

FEATURE = "../../features/until.feature"


@scenario(FEATURE, "An Until with a comparison and a bar on a script's answer is valid")
def test_unt_001() -> None: ...


@scenario(FEATURE, "An Until condition accepts != and the documented aliases of the bar")
def test_unt_002() -> None: ...


@scenario(FEATURE, "An Until on a choice answer without a comparison is comparison_required")
def test_unt_003() -> None: ...


@scenario(FEATURE, "An Until that compares a choice with a label it does not have is unknown_label")
def test_unt_004() -> None: ...


@scenario(
    FEATURE,
    "An Until that compares a true_or_false answer with anything but true or false "
    "is unknown_label",
)
def test_unt_005() -> None: ...


@scenario(
    FEATURE,
    "An Until with a comparison on a plain value is condition_on_plain_value",
)
def test_unt_006() -> None: ...


@scenario(
    FEATURE,
    "A probability bar in an Until on an agent's answer is confidence_on_agent_answer",
)
def test_unt_007() -> None: ...


@scenario(
    FEATURE,
    "An Until with a comparison on an agent's answer and no bar is valid",
)
def test_unt_008() -> None: ...


@scenario(FEATURE, "A probability bar in an Until on an input is confidence_on_input")
def test_unt_009() -> None: ...


@scenario(FEATURE, "A probability bar in an Until on an aggregation is confidence_on_aggregate")
def test_unt_010() -> None: ...


@scenario(FEATURE, "An Until on an aggregation the key does not have is unknown_field")
def test_unt_011() -> None: ...


@scenario(FEATURE, "An Until on the whole key of an Aggregate is condition_on_plain_value")
def test_unt_012() -> None: ...


@scenario(FEATURE, "An Until with a comparison and a bar on a decision's answer is valid")
def test_unt_013() -> None: ...


@scenario(
    FEATURE,
    "An Until on a decision's choice answer without a comparison is comparison_required",
)
def test_unt_014() -> None: ...


@scenario(FEATURE, "An Until on a question the decision does not have is unknown_field")
def test_unt_015() -> None: ...


@scenario(FEATURE, "An Until on a whole decision is condition_on_plain_value")
def test_unt_016() -> None: ...


@scenario(FEATURE, "The text graph writes the Until condition in its canonical form")
def test_unt_017() -> None: ...


@scenario(FEATURE, "The Mermaid graph writes the Until condition in the loop's head")
def test_unt_018() -> None: ...


@scenario(
    FEATURE,
    "An Until on the value of a question of a decision is condition_on_plain_value",
)
def test_unt_019() -> None: ...


@scenario(
    FEATURE,
    "An Until on the confidence of a question of a decision is condition_on_plain_value",
)
def test_unt_020() -> None: ...


@scenario(
    FEATURE,
    "An Until on the value of a question the decision does not have "
    "is unknown_field on the question",
)
def test_unt_021() -> None: ...


@scenario(
    FEATURE,
    "An Until on a field a question of a decision does not have is unknown_field: "
    "its fields are value and confidence",
)
def test_unt_022() -> None: ...


@scenario(FEATURE, "An Until on the value of an aggregation is condition_on_plain_value")
def test_unt_023() -> None: ...


@scenario(FEATURE, "An Until on the confidence of an aggregation is condition_on_plain_value")
def test_unt_024() -> None: ...


@scenario(
    FEATURE,
    "An Until on the value of an aggregation the key does not have "
    "is unknown_field on the aggregation",
)
def test_unt_025() -> None: ...


@scenario(
    FEATURE,
    "An Until on a field an aggregation does not have is unknown_field: "
    "its fields are value and confidence",
)
def test_unt_026() -> None: ...
