"""Acceptance tests of features/structure_run.feature; the steps live in conftest.py."""

from pytest_bdd import scenario

FEATURE = "../../features/structure_run.feature"


@scenario(FEATURE, "A procedure whose Start is written last runs from Start")
def test_sru_001() -> None: ...


@scenario(FEATURE, "A procedure without Start does not run")
def test_sru_002() -> None: ...
