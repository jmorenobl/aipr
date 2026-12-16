"""Acceptance tests of features/declarations_run.feature."""

from pytest_bdd import scenario

FEATURE = "../../features/declarations_run.feature"


@scenario(FEATURE, "A typed Read hands the step the key as a plain Read does")
def test_dcr_001() -> None: ...


@scenario(
    FEATURE,
    "A step writes every key of its Produce: after the keyword, after a comma "
    "and on a line of its own",
)
def test_dcr_002() -> None: ...


@scenario(
    FEATURE,
    "A key of a Produce written after a comma is checked by the gates like any other",
)
def test_dcr_003() -> None: ...
