"""Acceptance tests of features/aggregate_sources_run.feature."""

from pytest_bdd import scenario

FEATURE = "../../features/aggregate_sources_run.feature"


@scenario(FEATURE, "One answer of a decision is resolved with its comparison and its bar")
def test_asr_001() -> None: ...


@scenario(FEATURE, "The run file names one answer of a decision by its question")
def test_asr_002() -> None: ...


@scenario(FEATURE, "A whole decision is resolved one answer per question")
def test_asr_003() -> None: ...


@scenario(
    FEATURE,
    "The run file names each answer of a whole decision by its question, "
    "in the order of the questions",
)
def test_asr_004() -> None: ...


@scenario(FEATURE, "A question through a list of decisions is resolved once per element")
def test_asr_005() -> None: ...


@scenario(
    FEATURE,
    "The run file names each element of a list of decisions by its position and its question",
)
def test_asr_006() -> None: ...


@scenario(FEATURE, "The whole key of an Aggregate is resolved one aggregation at a time")
def test_asr_007() -> None: ...


@scenario(
    FEATURE,
    "The run file names each aggregation of a whole Aggregate key, with no probability",
)
def test_asr_008() -> None: ...


@scenario(
    FEATURE,
    "fixed-policy fixes the work once and stops right after the check that passes",
)
def test_asr_009() -> None: ...


@scenario(FEATURE, "fixed-policy fails at the cap when a policy never clears the bar")
def test_asr_010() -> None: ...


@scenario(
    FEATURE,
    "An aggregation over the one answer a step reads is resolved from that answer",
)
def test_asr_011() -> None: ...


@scenario(FEATURE, "A whole list of decisions is resolved once per element and question")
def test_asr_012() -> None: ...


@scenario(
    FEATURE,
    "The run file names each answer of a whole list of decisions by its position and its question",
)
def test_asr_013() -> None: ...


@scenario(
    FEATURE,
    "An Aggregate in a loop over a list of decisions resolves the questions of each item",
)
def test_asr_014() -> None: ...


@scenario(
    FEATURE,
    "A question through a list of lists of decisions is resolved once per inner element",
)
def test_asr_015() -> None: ...


@scenario(
    FEATURE,
    "The run file names each element of a list of lists of decisions "
    "by both its positions and its question",
)
def test_asr_016() -> None: ...


@scenario(
    FEATURE,
    "A whole list of lists of decisions is resolved once per inner element and question",
)
def test_asr_017() -> None: ...


@scenario(
    FEATURE,
    "A list of decisions three lists deep is resolved once per innermost element, "
    "through a question and whole",
)
def test_asr_018() -> None: ...


@scenario(
    FEATURE,
    "A list of lists of plain answers is resolved once per inner element, "
    "named by both its positions",
)
def test_asr_019() -> None: ...
