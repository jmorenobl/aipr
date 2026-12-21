"""Acceptance tests of features/aggregate.feature."""

from pytest_bdd import scenario

FEATURE = "../../features/aggregate.feature"


@scenario(
    FEATURE,
    "An Aggregate over an agent's answer, read by a Route through one aggregation, is valid",
)
def test_agg_001() -> None: ...


@scenario(FEATURE, "Aggregate keywords are case-insensitive and accept the documented aliases")
def test_agg_002() -> None: ...


@scenario(FEATURE, "A probability bar on an agent's answer is confidence_on_agent_answer")
def test_agg_003() -> None: ...


@scenario(
    FEATURE,
    "A probability bar on a list collected from an agent's answer is confidence_on_agent_answer",
)
def test_agg_004() -> None: ...


@scenario(FEATURE, "A probability bar on an input is confidence_on_input")
def test_agg_005() -> None: ...


@scenario(FEATURE, "A probability bar on an aggregation's answer is confidence_on_aggregate")
def test_agg_006() -> None: ...


@scenario(FEATURE, "A choice answer in an aggregation without a comparison is comparison_required")
def test_agg_007() -> None: ...


@scenario(FEATURE, "A comparison with a label the choice does not have is unknown_label")
def test_agg_008() -> None: ...


@scenario(
    FEATURE,
    "A true_or_false answer compared with anything but true or false is unknown_label",
)
def test_agg_009() -> None: ...


@scenario(FEATURE, "An aggregation whose source is not in Read is source_not_read")
def test_agg_010() -> None: ...


@scenario(FEATURE, "An aggregation over a plain value is condition_on_plain_value")
def test_agg_011() -> None: ...


@scenario(FEATURE, "A Route that reads a whole aggregation key is condition_on_plain_value")
def test_agg_012() -> None: ...


@scenario(FEATURE, "A read of an aggregation the key does not have is unknown_field")
def test_agg_013() -> None: ...


@scenario(FEATURE, "A Route on an aggregation needs a branch for true and for false")
def test_agg_014() -> None: ...


@scenario(FEATURE, "Two aggregations with the same name in one step are duplicate_aggregation")
def test_agg_015() -> None: ...


@scenario(FEATURE, "An Aggregate without an Aggregations block is missing_clause")
def test_agg_016() -> None: ...


@scenario(
    FEATURE,
    "An Aggregate without Produce is missing_clause, and its readers are not reported again",
)
def test_agg_017() -> None: ...


@scenario(FEATURE, "An Aggregate's Produce with a type is a syntax_error")
def test_agg_018() -> None: ...


@scenario(FEATURE, "The graph draws an Aggregate as a step of kind aggregate")
def test_agg_019() -> None: ...


@scenario(FEATURE, "The Mermaid graph draws an Aggregate as a plain node")
def test_agg_020() -> None: ...


@scenario(
    FEATURE,
    "An aggregation over a list that was not collected from answers is condition_on_plain_value",
)
def test_agg_021() -> None: ...


@scenario(
    FEATURE,
    "A read of a field an aggregation does not have is unknown_field: "
    "its fields are value and confidence",
)
def test_agg_022() -> None: ...


@scenario(
    FEATURE,
    "A read of the value of an aggregation the key does not have "
    "is unknown_field on the aggregation",
)
def test_agg_023() -> None: ...
