"""Acceptance tests of features/aggregate_run.feature."""

from pytest_bdd import scenario

FEATURE = "../../features/aggregate_run.feature"


@scenario(FEATURE, "Answers whose probabilities are above the bars clear them")
def test_agr_001() -> None: ...


@scenario(
    FEATURE,
    "A probability equal to the bar does not clear it, and the answer counts against "
    "the aggregation",
)
def test_agr_002() -> None: ...


@scenario(
    FEATURE,
    "An answer without probabilities clears no bar, so every barred aggregation fails",
)
def test_agr_003() -> None: ...


@scenario(FEATURE, "A != condition reads one minus the probability of the label it names")
def test_agr_004() -> None: ...


@scenario(
    FEATURE,
    "All, Any and None over a collected list of mixed answers, and the Route follows "
    "the aggregation",
)
def test_agr_005() -> None: ...


@scenario(FEATURE, "When every answer holds, All and Any are true and None is false")
def test_agr_006() -> None: ...


@scenario(FEATURE, "A step that reads one aggregation receives it under the aggregation's name")
def test_agr_007() -> None: ...


@scenario(FEATURE, "Over an empty list, All and None are true and Any is false")
def test_agr_008() -> None: ...


@scenario(
    FEATURE,
    "A Loop Until watches an aggregation and ends right after the Aggregate that makes it true",
)
def test_agr_009() -> None: ...


@scenario(
    FEATURE,
    "A Loop Until on an aggregation that never holds fails at the cap and names it",
)
def test_agr_010() -> None: ...


@scenario(FEATURE, "The trace shows an Aggregate as a step of kind aggregate")
def test_agr_011() -> None: ...


@scenario(FEATURE, "The run file keeps how each answer resolved, per aggregation")
def test_agr_012() -> None: ...


@scenario(
    FEATURE,
    "A barred answer is recorded as what it counts for, and its probability is rounded",
)
def test_agr_013() -> None: ...


@scenario(FEATURE, "The resolutions of a collected list name each element by its position")
def test_agr_014() -> None: ...


@scenario(
    FEATURE,
    "A condition the answer does not meet counts against All and None even when it clears the bar",
)
def test_agr_015() -> None: ...
