"""Acceptance tests of features/aggregate_sources.feature."""

from pytest_bdd import scenario

FEATURE = "../../features/aggregate_sources.feature"


@scenario(
    FEATURE,
    "Aggregations over one answer of a decision, with a comparison and a bar, are valid",
)
def test_ags_001() -> None: ...


@scenario(FEATURE, "The fixed-policy example from the AIP repository is valid")
def test_ags_002() -> None: ...


@scenario(
    FEATURE,
    "A whole decision with a choice question, aggregated without a comparison, "
    "is comparison_required",
)
def test_ags_003() -> None: ...


@scenario(
    FEATURE,
    "A whole decision compared with a label its true_or_false answers cannot take is unknown_label",
)
def test_ags_004() -> None: ...


@scenario(
    FEATURE,
    "One choice answer of a decision, aggregated without a comparison, is comparison_required",
)
def test_ags_005() -> None: ...


@scenario(
    FEATURE,
    "An aggregation over a question the decision does not have is unknown_field",
)
def test_ags_006() -> None: ...


@scenario(
    FEATURE,
    "Aggregations over a question through a list of decisions, with a comparison and a bar, "
    "are valid",
)
def test_ags_007() -> None: ...


@scenario(
    FEATURE,
    "A choice question through a list of decisions, aggregated without a comparison, "
    "is comparison_required",
)
def test_ags_008() -> None: ...


@scenario(
    FEATURE,
    "A question the decisions of a list do not have is unknown_field",
)
def test_ags_009() -> None: ...


@scenario(
    FEATURE,
    "The whole key of an Aggregate is a source of every aggregation in it",
)
def test_ags_010() -> None: ...


@scenario(
    FEATURE,
    "A probability bar on the whole key of an Aggregate is confidence_on_aggregate",
)
def test_ags_011() -> None: ...


@scenario(
    FEATURE,
    "An aggregation compared with anything but true or false is unknown_label",
)
def test_ags_012() -> None: ...


@scenario(
    FEATURE,
    "A list collected from a choice, aggregated without a comparison, is comparison_required",
)
def test_ags_013() -> None: ...


@scenario(
    FEATURE,
    "A list collected from a key that is not an answer is condition_on_plain_value",
)
def test_ags_014() -> None: ...


@scenario(FEATURE, "An aggregation whose source is written exactly as the Read is valid")
def test_ags_015() -> None: ...


@scenario(
    FEATURE,
    "A Read of one answer does not cover an aggregation over the whole decision",
)
def test_ags_016() -> None: ...


@scenario(
    FEATURE,
    "A Read of one answer does not cover an aggregation over another answer of the decision",
)
def test_ags_017() -> None: ...


@scenario(
    FEATURE,
    "An aggregation over an aggregation the Aggregate's key does not have is unknown_field",
)
def test_ags_018() -> None: ...


@scenario(
    FEATURE,
    "An aggregation over the value of an aggregation the Aggregate's key does not have "
    "is unknown_field on the aggregation",
)
def test_ags_019() -> None: ...


@scenario(
    FEATURE,
    "An aggregation over the value of an aggregation is condition_on_plain_value",
)
def test_ags_020() -> None: ...


@scenario(
    FEATURE,
    "An aggregation over the confidence of an aggregation is condition_on_plain_value",
)
def test_ags_021() -> None: ...


@scenario(
    FEATURE,
    "An aggregation over a field an aggregation does not have is unknown_field: "
    "its fields are value and confidence",
)
def test_ags_022() -> None: ...


@scenario(
    FEATURE,
    "An aggregation over the value of an answer is condition_on_plain_value",
)
def test_ags_023() -> None: ...


@scenario(
    FEATURE,
    "An aggregation over a field an answer does not have is unknown_field: "
    "its fields are value and confidence",
)
def test_ags_024() -> None: ...


@scenario(
    FEATURE,
    "An aggregation over the value of a question of a decision is condition_on_plain_value",
)
def test_ags_025() -> None: ...


@scenario(
    FEATURE,
    "An aggregation over the value of a question the decision does not have "
    "is unknown_field on the question",
)
def test_ags_026() -> None: ...


@scenario(
    FEATURE,
    "An aggregation over a field a choice question of a decision does not have "
    "is unknown_field: its fields are value and confidence",
)
def test_ags_027() -> None: ...


@scenario(
    FEATURE,
    "An aggregation over the value of a question through a list of decisions "
    "is condition_on_plain_value",
)
def test_ags_028() -> None: ...


@scenario(
    FEATURE,
    "An aggregation over the value of a question the decisions of a list do not have "
    "is unknown_field on the question",
)
def test_ags_029() -> None: ...


@scenario(
    FEATURE,
    "An aggregation over a field of a string is unknown_field: a string has no fields",
)
def test_ags_030() -> None: ...


@scenario(
    FEATURE,
    "An aggregation over a field through a list is condition_on_plain_value",
)
def test_ags_031() -> None: ...


@scenario(
    FEATURE,
    "An aggregation over a field through a list of collected plain values "
    "is condition_on_plain_value",
)
def test_ags_032() -> None: ...


@scenario(
    FEATURE,
    "An aggregation over the value through a list of collected answers is condition_on_plain_value",
)
def test_ags_033() -> None: ...


@scenario(
    FEATURE,
    "An aggregation over another field through a list of collected answers "
    "is unknown_field: its fields are value and confidence",
)
def test_ags_034() -> None: ...


@scenario(
    FEATURE,
    "An aggregation over the value of the whole key of an Aggregate "
    "is unknown_field on the aggregation",
)
def test_ags_035() -> None: ...


@scenario(
    FEATURE,
    "A choice question of the item of a list of collected decisions, aggregated without "
    "a comparison, is comparison_required",
)
def test_ags_036() -> None: ...


@scenario(
    FEATURE,
    "A question the item of a list of collected decisions does not have is unknown_field, "
    "named as it is written",
)
def test_ags_037() -> None: ...


@scenario(
    FEATURE,
    "An aggregation over the value of a question of the item of a list of collected decisions "
    "is condition_on_plain_value",
)
def test_ags_038() -> None: ...


@scenario(
    FEATURE,
    "A question of the item of a list of collected decisions compared with a label "
    "it does not have is unknown_label",
)
def test_ags_039() -> None: ...


@scenario(
    FEATURE,
    "An aggregation over a field a question of the item does not have is unknown_field: "
    "its fields are value and confidence",
)
def test_ags_040() -> None: ...


@scenario(
    FEATURE,
    "The item of a list collected from a choice, aggregated without a comparison, "
    "is comparison_required",
)
def test_ags_041() -> None: ...


@scenario(
    FEATURE,
    "A probability bar on the item of a list collected from an agent's answer "
    "is confidence_on_agent_answer",
)
def test_ags_042() -> None: ...


@scenario(
    FEATURE,
    "The item of a list nothing collected is condition_on_plain_value: "
    "an item with no type is no answer",
)
def test_ags_043() -> None: ...


@scenario(
    FEATURE,
    "A question through a list of decisions compared with a label it does not have "
    "is unknown_label",
)
def test_ags_044() -> None: ...


@scenario(
    FEATURE,
    "A list collected from a choice compared with a label it does not have is unknown_label",
)
def test_ags_045() -> None: ...


@scenario(
    FEATURE,
    "The item of a list of collected decisions, aggregated whole without a comparison, "
    "is comparison_required on its choice question",
)
def test_ags_046() -> None: ...


@scenario(
    FEATURE,
    "A true_or_false question through a list of decisions compared with anything "
    "but true or false is unknown_label",
)
def test_ags_047() -> None: ...


@scenario(
    FEATURE,
    "A whole list of decisions compared with a label is unknown_label on its "
    "true_or_false question",
)
def test_ags_048() -> None: ...


@scenario(
    FEATURE,
    "A whole list of decisions compared with true is unknown_label on its choice question",
)
def test_ags_049() -> None: ...


@scenario(
    FEATURE,
    "A whole list of decisions with a choice question, aggregated without a comparison, "
    "is comparison_required",
)
def test_ags_050() -> None: ...


@scenario(
    FEATURE,
    "A choice question through a list of lists of decisions, aggregated without a comparison, "
    "is comparison_required",
)
def test_ags_051() -> None: ...


@scenario(
    FEATURE,
    "A whole list of lists of decisions compared with a label is unknown_label "
    "on its true_or_false question",
)
def test_ags_052() -> None: ...


@scenario(
    FEATURE,
    "An aggregation over the value of a question through a list of lists of decisions "
    "is condition_on_plain_value",
)
def test_ags_053() -> None: ...


@scenario(
    FEATURE,
    "A whole list of decisions three lists deep compared with a label is unknown_label "
    "on its true_or_false question",
)
def test_ags_054() -> None: ...


@scenario(
    FEATURE,
    "A list of lists of choice answers aggregated without a comparison is comparison_required",
)
def test_ags_055() -> None: ...


@scenario(
    FEATURE,
    "An aggregation over a list of lists of plain values is condition_on_plain_value",
)
def test_ags_056() -> None: ...
