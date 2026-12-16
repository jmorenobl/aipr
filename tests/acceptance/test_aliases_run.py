"""Acceptance tests of features/aliases_run.feature."""

from pytest_bdd import scenario

FEATURE = "../../features/aliases_run.feature"


@scenario(FEATURE, "A procedure written with aliases runs from Start to End")
def test_alr_001() -> None: ...


@scenario(FEATURE, "Max bounds a loop and Next_Pass ends each pass")
def test_alr_002() -> None: ...
