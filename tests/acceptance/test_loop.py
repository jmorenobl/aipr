"""Acceptance tests of features/loop.feature."""

from pytest_bdd import scenario

FEATURE = "../../features/loop.feature"


@scenario(FEATURE, "A procedure with a Loop Until block is valid")
def test_loo_001() -> None: ...


@scenario(FEATURE, "The make_procedure example from the AIP repository is valid")
def test_loo_002() -> None: ...


@scenario(FEATURE, "A loop without At_Most is rejected")
def test_loo_003() -> None: ...


@scenario(FEATURE, "A loop block without its exit line is rejected")
def test_loo_004() -> None: ...


@scenario(FEATURE, "A step in a loop body that goes to a step outside it is rejected")
def test_loo_005() -> None: ...


@scenario(FEATURE, "A step outside a loop that goes into its body is rejected")
def test_loo_006() -> None: ...


@scenario(FEATURE, "Continue outside a loop body is rejected")
def test_loo_007() -> None: ...


@scenario(FEATURE, "End written inside a loop body is rejected")
def test_loo_008() -> None: ...


@scenario(FEATURE, "A loop with no steps is rejected")
def test_loo_009() -> None: ...


@scenario(FEATURE, "A flow that goes back to an earlier step without a loop is rejected")
def test_loo_010() -> None: ...


@scenario(FEATURE, "A loop whose Until watches a key nothing produces is rejected")
def test_loo_011() -> None: ...


@scenario(FEATURE, "A loop whose Until watches a plain value is rejected")
def test_loo_012() -> None: ...


@scenario(FEATURE, "A step that produces the runtime's key index is rejected")
def test_loo_013() -> None: ...


@scenario(FEATURE, "Two steps on one path that produce the same key outside a loop are rejected")
def test_loo_014() -> None: ...


@scenario(
    FEATURE,
    "A key the body may not have written when the loop ends is not available to a step after it",
)
def test_loo_015() -> None: ...


@scenario(FEATURE, "The arms of a Route may produce the same key")
def test_loo_016() -> None: ...


@scenario(FEATURE, "A counted loop is reported as unsupported")
def test_loo_017() -> None: ...


@scenario(FEATURE, "A loop inside another loop is reported as unsupported")
def test_loo_018() -> None: ...
