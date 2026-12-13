"""Acceptance tests of features/loop.feature."""

from pytest_bdd import scenario

FEATURE = "../../features/loop.feature"


@scenario(FEATURE, "A procedure with a Loop Until block is valid")
def test_loo_001() -> None: ...


@scenario(FEATURE, "The make_procedure example from the AIP repository is valid")
def test_loo_002() -> None: ...
