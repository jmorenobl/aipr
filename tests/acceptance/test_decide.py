"""Acceptance tests of features/decide.feature."""

from pytest_bdd import scenario

FEATURE = "../../features/decide.feature"


@scenario(
    FEATURE,
    "A Decide whose answer a Route reads, with criteria and a named instruction, is valid",
)
def test_dec_001() -> None: ...


@scenario(FEATURE, "Decide keywords are case-insensitive and accept the documented aliases")
def test_dec_002() -> None: ...


@scenario(FEATURE, "A Decide with History is reported as unsupported")
def test_dec_003() -> None: ...


@scenario(FEATURE, "A Decide that reads nothing is valid with a warning")
def test_dec_004() -> None: ...


@scenario(FEATURE, "The warning of a Decide that reads nothing is in the JSON diagnostics")
def test_dec_005() -> None: ...


@scenario(FEATURE, "A Decide without questions is refused")
def test_dec_006() -> None: ...


@scenario(
    FEATURE,
    "A Decide without Produce is refused once, not again at each reader of its key",
)
def test_dec_007() -> None: ...


@scenario(FEATURE, "A Decide's Produce with a type is a syntax error")
def test_dec_008() -> None: ...


@scenario(FEATURE, "A choice question with fewer than two labels is refused")
def test_dec_009() -> None: ...


@scenario(FEATURE, "A true_or_false question with labels is refused")
def test_dec_010() -> None: ...


@scenario(FEATURE, "A question asked twice in one Decide is refused at the second")
def test_dec_011() -> None: ...


@scenario(FEATURE, "A criterion for a label the question does not have is refused")
def test_dec_012() -> None: ...


@scenario(FEATURE, "Reading a question the decision does not have is refused")
def test_dec_013() -> None: ...


@scenario(FEATURE, "A Route that reads a whole decision is refused")
def test_dec_014() -> None: ...


@scenario(FEATURE, "A Route on a decision's answer needs a branch for every label")
def test_dec_015() -> None: ...


@scenario(
    FEATURE,
    "A Route branch for a value the decision's answer cannot take is refused",
)
def test_dec_016() -> None: ...


@scenario(FEATURE, "A question that interpolates a key nothing produces is refused")
def test_dec_017() -> None: ...


@scenario(FEATURE, "A decision key that another step already produces is refused")
def test_dec_018() -> None: ...


@scenario(
    FEATURE,
    "A Decide in a For body, with a question composed from the item, is valid",
)
def test_dec_019() -> None: ...


@scenario(FEATURE, "A decision model in aipr.toml that is not a table is refused")
def test_dec_020() -> None: ...


@scenario(FEATURE, "A decision model in aipr.toml without a model name is refused")
def test_dec_021() -> None: ...


@scenario(FEATURE, "The billing-support example from the AIP repository is valid")
def test_dec_022() -> None: ...


@scenario(FEATURE, "The text graph shows a Decide step by its kind")
def test_dec_023() -> None: ...


@scenario(FEATURE, "The Mermaid graph draws a Decide step as a plain node")
def test_dec_024() -> None: ...
