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
