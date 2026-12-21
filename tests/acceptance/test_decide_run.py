"""Acceptance tests of features/decide_run.feature."""

from pytest_bdd import scenario

FEATURE = "../../features/decide_run.feature"


@scenario(
    FEATURE,
    "The request carries the model, the keys the step reads and one question per line",
)
def test_der_001() -> None: ...


@scenario(FEATURE, "Each answer keeps the model's fields and adds its value")
def test_der_002() -> None: ...


@scenario(FEATURE, "A probability of yes of exactly one half is true, with no confidence")
def test_der_003() -> None: ...


@scenario(FEATURE, "The trace shows a Decide step by its kind")
def test_der_004() -> None: ...


@scenario(
    FEATURE,
    "The record of a Decide names the model that answered and the endpoint it asked",
)
def test_der_005() -> None: ...


@scenario(FEATURE, "A run with no decision model fails at the Decide")
def test_der_006() -> None: ...


@scenario(FEATURE, "A model that answers with an HTTP error fails the run and says why")
def test_der_007() -> None: ...


@scenario(FEATURE, "A model nobody answers at fails the run")
def test_der_008() -> None: ...


@scenario(FEATURE, "A reply that is not a JSON object fails the run")
def test_der_009() -> None: ...


@scenario(FEATURE, "A reply without an answer for a question fails the run")
def test_der_010() -> None: ...


@scenario(FEATURE, "A reply with a label the question does not have fails the run")
def test_der_011() -> None: ...


@scenario(
    FEATURE,
    "A key a question interpolates composes the question and is not sent as data",
)
def test_der_012() -> None: ...


@scenario(
    FEATURE,
    "A step that reads one answer of a decision gets the whole answer under the question's name",
)
def test_der_013() -> None: ...


@scenario(
    FEATURE,
    "A Route's confidence check reads the model's confidence, not the label's probability",
)
def test_der_014() -> None: ...


@scenario(
    FEATURE,
    "A Decide in a For body asks the model once per pass, with that pass's item in the question",
)
def test_der_015() -> None: ...


@scenario(FEATURE, "A For collects each pass's decision whole, in the order of the list")
def test_der_016() -> None: ...


@scenario(FEATURE, "billing-support escalates an angry customer to a ticket")
def test_der_017() -> None: ...


@scenario(
    FEATURE,
    "billing-support escalates a customer the model is unsure of, even when it says calm",
)
def test_der_018() -> None: ...


@scenario(
    FEATURE,
    "billing-support has the agent draft a reply for a calm customer, "
    "with the policy in the prompt",
)
def test_der_019() -> None: ...


@scenario(FEATURE, "A noul outside 0 to 1 is not a noul answer and fails the step")
def test_der_020() -> None: ...


@scenario(FEATURE, "A reply with NaN is not a JSON object and fails the run")
def test_der_021() -> None: ...


@scenario(
    FEATURE,
    "A choice whose confidence is outside 0 to 1 is not a choice answer and fails the step",
)
def test_der_022() -> None: ...


@scenario(FEATURE, "A reply with a label the question does not have fails with invalid_output")
def test_der_023() -> None: ...


@scenario(FEATURE, "A reply that leaves a question unanswered fails with invalid_output")
def test_der_024() -> None: ...


@scenario(
    FEATURE,
    "A reply with an answer to a question the step does not ask fails with invalid_output",
)
def test_der_025() -> None: ...
